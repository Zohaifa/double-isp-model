"""Build phase0-topology.pkt for the double-isp-model project.

Uses Packet Tracer 7.1 sample files shipped with PT 9.0.1 as device templates
(PT upgrades 7.x files automatically on open).
"""
import copy, os, random, re, sys, uuid
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ptcrypt import decrypt_pkt, encrypt_pkt

SAVES = r"C:\Program Files\Cisco Packet Tracer 9.0.1\saves\01 Networking"
BASE = SAVES + r"\LLDP\lldp_sample.pkt"                                    # 2911, 2960-24TT
SRV = SAVES + r"\Wireless\Wireless LAN\WLC\wlc_pt_simple_wlan_wpa_radius.pkt"  # Server-PT
PCF = SAVES + r"\VoIP\voip_local_all_phone_devices.pkt"                     # wired PC-PT
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'phase0-topology.pkt')

random.seed(20261211)


def load(path):
    return ET.fromstring(decrypt_pkt(open(path, 'rb').read()))


def proto(root, model):
    for d in root.find('NETWORK/DEVICES'):
        if d.find('ENGINE/TYPE').get('model') == model:
            return d
    raise KeyError(model)


base = load(BASE)
protos = {
    '2911': proto(base, '2911'),
    '2960-24TT': proto(base, '2960-24TT'),
    'Server-PT': proto(load(SRV), 'Server-PT'),
    'PC-PT': proto(load(PCF), 'PC-PT'),
}

# name, model, logical x, y, (ip, mask, gw) for hosts
DEVICES = [
    ('Cloud-Server', 'Server-PT', 400, 40, ('8.8.8.8', '255.255.255.0', '8.8.8.1')),
    ('Internet-Router', '2911', 400, 150, None),
    ('ISP-A', '2911', 250, 260, None),
    ('ISP-B', '2911', 550, 260, None),
    ('R1', '2911', 250, 380, None),
    ('R2', '2911', 550, 380, None),
    ('SW1', '2960-24TT', 400, 490, None),
    ('PC1', 'PC-PT', 300, 600, ('192.168.10.10', '255.255.255.0', '192.168.10.1')),
    ('PC2', 'PC-PT', 500, 600, ('192.168.10.11', '255.255.255.0', '192.168.10.1')),
]
LINKS = [  # from, port, to, port, cable
    ('R1', 'GigabitEthernet0/0', 'SW1', 'FastEthernet0/1', 'eStraightThrough'),
    ('R2', 'GigabitEthernet0/0', 'SW1', 'FastEthernet0/2', 'eStraightThrough'),
    ('PC1', 'FastEthernet0', 'SW1', 'FastEthernet0/3', 'eStraightThrough'),
    ('PC2', 'FastEthernet0', 'SW1', 'FastEthernet0/4', 'eStraightThrough'),
    ('R1', 'GigabitEthernet0/2', 'R2', 'GigabitEthernet0/2', 'eCrossOver'),
    ('R1', 'GigabitEthernet0/1', 'ISP-A', 'GigabitEthernet0/0', 'eCrossOver'),
    ('R2', 'GigabitEthernet0/1', 'ISP-B', 'GigabitEthernet0/0', 'eCrossOver'),
    ('ISP-A', 'GigabitEthernet0/1', 'Internet-Router', 'GigabitEthernet0/0', 'eCrossOver'),
    ('ISP-B', 'GigabitEthernet0/1', 'Internet-Router', 'GigabitEthernet0/1', 'eCrossOver'),
    ('Internet-Router', 'GigabitEthernet0/2', 'Cloud-Server', 'FastEthernet0', 'eCrossOver'),
]

# ---------------------------------------------------------------- physical workspace
pw = base.find('PHYSICALWORKSPACE')
office = None
for n in pw.iter('NODE'):
    if n.find('NAME').text == 'Corporate Office':
        office = n
# path of the office node
def node_path(target):
    def rec(e, path):
        for n in e.findall('NODE') + [c for ch in e.findall('CHILDREN') for c in ch.findall('NODE')]:
            p = path + [n.find('UUID_STR').text]
            if n is target:
                return p
            r = rec(n, p)
            if r:
                return r
    return rec(pw, [])
office_path = node_path(office)

# template device node, then strip all device (TYPE 6) nodes everywhere
dev_node_tpl = None
for parent in list(pw.iter('CHILDREN')):
    for n in list(parent.findall('NODE')):
        if n.find('TYPE').text == '6':
            if dev_node_tpl is None:
                dev_node_tpl = copy.deepcopy(n)
            parent.remove(n)
office_children = office.find('CHILDREN')

# remove notes / reset scenario
notes = pw.find('NOTES')
for nt in list(notes):
    notes.remove(nt)

# ---------------------------------------------------------------- devices
devs_el = base.find('NETWORK/DEVICES')
links_el = base.find('NETWORK/LINKS')
link_tpl = copy.deepcopy(links_el[0])
for e in list(devs_el):
    devs_el.remove(e)
for e in list(links_el):
    links_el.remove(e)

used_macs = set()


def new_mac():
    while True:
        m = '00D0.%02X%02X.%02X%02X' % tuple(random.randrange(256) for _ in range(4))
        if m not in used_macs:
            used_macs.add(m)
            return m


def ll_from_mac(mac):
    h = mac.replace('.', '')
    b = bytearray.fromhex(h)
    b[0] ^= 2
    eui = b[:3] + b'\xff\xfe' + b[3:]
    groups = ['%X' % int.from_bytes(eui[i:i + 2], 'big') for i in range(0, 8, 2)]
    return 'FE80::' + ':'.join(groups)


mem_counter = [3000000000]


def new_mem():
    mem_counter[0] += random.randrange(1000, 90000)
    return str(mem_counter[0])


index = {}
dev_addr = {}
for i, (name, model, x, y, ipcfg) in enumerate(DEVICES):
    d = copy.deepcopy(protos[model])
    eng = d.find('ENGINE')
    eng.find('NAME').text = name
    # unique MACs per port (MACADDRESS + BIA share value), link-locals
    for port in eng.iter('PORT'):
        mac_el = port.find('MACADDRESS')
        if mac_el is None or not (mac_el.text or '').strip():
            continue
        m = new_mac()
        mac_el.text = m
        if port.find('BIA') is not None:
            port.find('BIA').text = m
        dll = port.find('IPV6_DEFAULT_LINK_LOCAL')
        if dll is not None and dll.text:
            dll.text = ll_from_mac(m)
        ll = port.find('IPV6_LINK_LOCAL')
        if ll is not None and ll.text:
            ll.text = ll_from_mac(m)
    # any remaining MAC-like fields elsewhere (e.g. switch base MAC)
    for el in eng.iter():
        if el.tag in ('MACADDRESS', 'BIA', 'BASE_MAC', 'MAC_ADDRESS') and el.text and re.fullmatch(r'[0-9A-F]{4}\.[0-9A-F]{4}\.[0-9A-F]{4}', el.text) and el.text not in used_macs:
            el.text = new_mac()
    sn = eng.find('SERIALNUMBER')
    old_sn = sn.text if sn is not None else None
    if sn is not None and sn.text:
        sn.text = sn.text[:3] + ''.join(random.choice('0123456789ABCDEFGHJKLMNPQRSTUVWXYZ') for _ in range(len(sn.text) - 3))
    # hostname in IOS configs
    for cfg in ('RUNNINGCONFIG', 'STARTUPCONFIG'):
        c = eng.find(cfg)
        if c is None:
            continue
        lines = c.findall('LINE')
        for ln in lines:
            if ln.text and ln.text.startswith('hostname '):
                ln.text = 'hostname ' + name
            elif ln.text and ln.text.strip() == 'lldp run':
                ln.text = '!'
            elif ln.text and old_sn and old_sn in ln.text:
                ln.text = ln.text.replace(old_sn, sn.text)
    # host IP config
    if ipcfg:
        ip, mask, gw = ipcfg
        for port in eng.find('MODULE').iter('PORT'):
            if port.find('TYPE').text == 'eCopperFastEthernet':
                port.find('IP').text = ip
                port.find('SUBNET').text = mask
                port.find('PORT_GATEWAY').text = gw
                if port.find('PORT_DHCP_ENABLE') is not None:
                    port.find('PORT_DHCP_ENABLE').text = 'false'
                if port.find('UP_METHOD') is not None:
                    port.find('UP_METHOD').text = '5'
                break
        if eng.find('GATEWAY') is not None:
            eng.find('GATEWAY').text = gw
    # workspace
    ws = d.find('WORKSPACE')
    lg = ws.find('LOGICAL')
    lg.find('X').text = str(x)
    lg.find('Y').text = str(y)
    lg.find('MEM_ADDR').text = new_mem()
    lg.find('DEV_ADDR').text = new_mem()
    dev_addr[name] = lg.find('DEV_ADDR').text
    u = '{%s}' % uuid.uuid4()
    ws.find('PHYSICAL').text = ','.join(office_path + [u])
    px, py = 60 + 70 * i, 120
    cpur = ws.find('PHYSICAL_CPUR')
    if cpur is not None:
        for tag, val in (('X', px), ('Y', py)):
            if cpur.find(tag) is not None:
                cpur.find(tag).text = str(val)
        if cpur.find('PARENT_PATH') is not None:
            cpur.find('PARENT_PATH').text = ','.join(office_path)
        if cpur.find('CONTAINER_ID') is not None:
            cpur.find('CONTAINER_ID').text = office_path[-1]
        if cpur.find('ORIGINAL_DEVICE_UUID') is not None:
            cpur.find('ORIGINAL_DEVICE_UUID').text = '{%s}' % uuid.uuid4()
        for tag in ('SLOT', 'SUBSLOT'):
            if cpur.find(tag) is not None:
                cpur.find(tag).text = '0'
    devs_el.append(d)
    index[name] = i
    # physical node
    n = copy.deepcopy(dev_node_tpl)
    n.find('NAME').text = name
    n.find('UUID_STR').text = u
    n.find('X').text = str(px)
    n.find('Y').text = str(py)
    for tag in ('SLOT', 'SUB_SLOT'):
        if n.find(tag) is not None:
            n.find(tag).text = '0'
    office_children.append(n)

# ---------------------------------------------------------------- links
for a, pa, b, pb, cable in LINKS:
    l = copy.deepcopy(link_tpl)
    c = l.find('CABLE')
    c.find('FROM').text = str(index[a])
    c.find('TO').text = str(index[b])
    ports = c.findall('PORT')
    ports[0].text, ports[1].text = pa, pb
    c.find('FROM_DEVICE_MEM_ADDR').text = dev_addr[a]
    c.find('TO_DEVICE_MEM_ADDR').text = dev_addr[b]
    c.find('FROM_PORT_MEM_ADDR').text = new_mem()
    c.find('TO_PORT_MEM_ADDR').text = new_mem()
    c.find('TYPE').text = cable
    c.find('LENGTH').text = '1'
    links_el.append(l)

desc = base.find('NETWORK/DESCRIPTION')
if desc is not None:
    desc.text = 'Resilient Dual-Homed Enterprise Edge - Phase 0 topology (no router configs yet)'

xml = b'<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(base, encoding='utf-8') if False else ET.tostring(base, encoding='utf-8')
if xml.startswith(b'<?xml'):
    xml = xml.split(b'?>', 1)[1].lstrip()
open(os.path.join(os.path.dirname(OUT), 'tools', 'phase0-topology.xml'), 'wb').write(xml)
data = encrypt_pkt(xml)
assert decrypt_pkt(data) == xml
open(OUT, 'wb').write(data)
print('wrote', os.path.abspath(OUT), len(data), 'bytes;', len(DEVICES), 'devices,', len(LINKS), 'links')

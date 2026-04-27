#!/usr/bin/env python
import xml.etree.ElementTree as etree
import os
import csv
import argparse

def get_host_data(root):
    """Traverses the xml tree and builds lists of scan information."""
    host_data = []

    for host in root.findall('host'):
        # 상태 체크
        status = host.find('status')
        if status is None or status.attrib.get('state') != 'up':
            continue

        # IP
        address = host.find('address')
        ip_address = address.attrib.get('addr', '') if address is not None else ''

        # Hostname
        hostname_el = host.find('hostnames/hostname')
        host_name = hostname_el.attrib.get('name', '') if hostname_el is not None else ''

        # OS
        os_el = host.find('os/osmatch')
        os_name = os_el.attrib.get('name', '') if os_el is not None else ''

        ports_el = host.find('ports')
        if ports_el is None:
            host_data.append([ip_address, host_name])
            continue

        for port in ports_el.findall('port'):
            # 포트 상태 체크
            state = port.find('state')
            if state is None or state.attrib.get('state') != 'open':
                continue

            proto = port.attrib.get('protocol', '')
            port_id = port.attrib.get('portid', '')

            # service 한 번만 가져오기
            service_el = port.find('service')
            service = service_el.attrib.get('name', '') if service_el is not None else ''
            product = service_el.attrib.get('product', '') if service_el is not None else ''
            version = service_el.attrib.get('version', '') if service_el is not None else ''

            # 공백 제거 + product/version 조합
            product_version = ' '.join(filter(None, [product.strip(), version.strip()]))

            # 데이터 구성
            port_data = [
                ip_address,
                host_name,
                os_name,
                proto,
                port_id,
                service,
                product_version
            ]

            host_data.append(port_data)

    return host_data


def parse_xml(filename):
    try:
        tree = etree.parse(filename)
    except Exception as error:
        print(f"[-] XML parsing error: {error}")
        exit()

    return get_host_data(tree.getroot())


def parse_to_csv(data):
    if not os.path.isfile(csv_name):
        csv_file = open(csv_name, 'w', newline='')
        csv_writer = csv.writer(csv_file)

        top_row = [
            'IP', 'Host', 'OS', 'Proto', 'Port',
            'Service', 'Product'
        ]
        csv_writer.writerow(top_row)

        print(f'\n[+] New file created: {csv_name}\n')
    else:
        try:
            csv_file = open(csv_name, 'a', newline='')
        except PermissionError:
            print(f"\n[-] Permission denied: {csv_name}")
            print("[*] Printing to terminal instead:\n")
            for item in data:
                print(' '.join(item))
            exit()

        csv_writer = csv.writer(csv_file)
        print(f'\n[+] Appending to existing file: {csv_name}\n')

    for item in data:
        csv_writer.writerow(item)

    csv_file.close()


def print_data(data):
    """Print ip:port format."""
    for item in data:
        ip = item[0]
        port = item[4]
        print(f"{ip}:{port}")


def main():
    for filename in args.filename:
        if not os.path.exists(filename):
            print(f"[-] File not found: {filename}")
            continue

        # 간단한 ENTITY 체크
        with open(filename) as fh:
            if '<!entity' in fh.read().lower():
                print(f"[-] ENTITY detected, skipping: {filename}")
                continue

        data = parse_xml(filename)

        if not data:
            print("[*] No open ports found.")
            continue

        if args.csv:
            parse_to_csv(data)

        if args.print_all:
            print_data(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()

    parser.add_argument("-p", "--print_all",
                        help="Displays IP:Port",
                        action="store_true")

    parser.add_argument("-csv", "--csv",
                        nargs='?', const='scan.csv',
                        help="Output CSV file")

    parser.add_argument("-f", "--filename",
                        nargs='*',
                        help="Nmap XML file(s)")

    args = parser.parse_args()

    if not args.filename:
        parser.print_help()
        print("\n[-] Please specify input file with -f\n")
        exit()

    if not args.csv and not args.print_all:
        parser.print_help()
        print("\n[-] Choose output option: -csv or -p\n")
        exit()

    csv_name = args.csv
    main()
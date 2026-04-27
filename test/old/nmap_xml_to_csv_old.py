#!/usr/bin/env python
import xml.etree.ElementTree as etree
import os
import csv
import argparse

def get_host_data(root):
    """Traverses the xml tree and build lists of scan information
    and returns a list of lists.
    """
    host_data = []
    hosts = root.findall('host')
    for host in hosts:
        addr_info = []

        # Ignore hosts that are not 'up'
        if not host.findall('status')[0].attrib['state'] == 'up':
            continue
        
        # Get IP address and host info. If no hostname, then ''
        ip_address = host.findall('address')[0].attrib['addr']
        host_name_element = host.findall('hostnames')
        try:
            host_name = host_name_element[0].findall('hostname')[0].attrib['name']
        except IndexError:
            host_name = ''
        
        # Get the OS information if available, else ''
        try:
            os_element = host.findall('os')
            os_name = os_element[0].findall('osmatch')[0].attrib['name']
        except IndexError:
            os_name = ''
        
        # Get information on ports and services
        try:
            port_element = host.findall('ports')
            ports = port_element[0].findall('port')
            for port in ports:
                port_data = []

                # Ignore ports that are not 'open'
                if not port.findall('state')[0].attrib['state'] == 'open':
                    continue
                
                try:
                    proto = port.attrib['protocol']
                except (IndexError, KeyError):
                    proto = ''
                try:
                    port_id = port.attrib['portid']
                except (IndexError, KeyError):
                    port_id = ''
                try:
                    service = port.findall('service')[0].attrib['name']
                except (IndexError, KeyError):
                    service = ''
                try:
                    product = port.findall('service')[0].attrib['product']
                except (IndexError, KeyError):
                    product = ''
                try:
                    version = port.findall('service')[0].attrib['version']
                except (IndexError, KeyError):
                    version = ''
                try:
                    servicefp = port.findall('service')[0].attrib['servicefp']
                except (IndexError, KeyError):
                    servicefp = ''
                try:
                    script_id = port.findall('script')[0].attrib['id']
                except (IndexError, KeyError):
                    script_id = ''
                try:
                    script_output = port.findall('script')[0].attrib['output']
                except (IndexError, KeyError):
                    script_output = ''
                
                # 공백 제거
                product = product.strip() if product else ''
                version = version.strip() if version else ''

                # product + version 조합 처리
                if product and version:
                    product_version = f"{product} {version}"
                elif product:
                    product_version = product
                elif version:
                    product_version = version
                else:
                    product_version = ''

                # Create a list of the port data
                port_data.extend((ip_address, host_name, os_name,
                                  proto, port_id, service, product_version))
                
                # port_data.extend((ip_address, host_name, os_name,
                #                   proto, port_id, service, product, servicefp,
                #                   script_id, script_output))
                
                # Add the port data to the host data
                host_data.append(port_data)

        # If no port information, just create a list of host information
        except IndexError:
            addr_info.extend((ip_address, host_name))
            host_data.append(addr_info)
    return host_data

def parse_xml(filename):
    """Given an XML filename, reads and parses the XML file and passes the 
    the root node of type xml.etree.ElementTree.Element to the get_host_data
    function, which will futher parse the data and return a list of lists
    containing the scan data for a host or hosts."""
    try:
        tree = etree.parse(filename)
    except Exception as error:
        print("[-] A an error occurred. The XML may not be well formed. "
              "Please review the error and try again: {}".format(error))
        exit()
    root = tree.getroot()
    scan_data = get_host_data(root)
    return scan_data

def parse_to_csv(data):
    """Given a list of data, adds the items to (or creates) a CSV file."""
    if not os.path.isfile(csv_name):
        csv_file = open(csv_name, 'w', newline='')
        csv_writer = csv.writer(csv_file)
        # top_row = [
        #     'IP', 'Host', 'OS', 'Proto', 'Port',
        #     'Service', 'Product', 'Service FP',
        #     'NSE Script ID', 'NSE Script Output', 'Notes'
        # ]
        top_row = [
            'IP', 'Host', 'OS', 'Proto', 'Port',
            'Service', 'Product'
        ]
        csv_writer.writerow(top_row)
        print('\n[+] The file {} does not exist. New file created!\n'.format(
                csv_name))
    else:
        try:
            csv_file = open(csv_name, 'a', newline='')
        except PermissionError as e:
            print("\n[-] Permission denied to open the file {}. "
                  "Check if the file is open and try again.\n".format(csv_name))
            print("Print data to the terminal:\n")
            for item in data:
                print(' '.join(item))
            exit()
        csv_writer = csv.writer(csv_file)
        print('\n[+] {} exists. Appending to file!\n'.format(csv_name))
    for item in data:
        csv_writer.writerow(item)
    csv_file.close()        

def print_data(data):
    """Prints the data to the terminal as ip:port."""
    for item in data:
        ip = item[0]
        port = item[4]
        print(f"{ip}:{port}")

def main():
    """Main function of the script."""
    for filename in args.filename:

        # Checks the file path
        if not os.path.exists(filename):
            parser.print_help()
            print("\n[-] The file {} cannot be found or you do not have "
                  "permission to open the file.".format(filename))
            continue

        # Read the file and check for entities
        with open(filename) as fh:
            contents = fh.read()
            if '<!entity' in contents.lower():
                print("[-] Error! This program does not permit XML "
                        "entities. Ignoring {}".format(filename))
                print("[*] Use -s (--skip_entity_check) to ignore this "
                        "check for XML entities.")
                continue
        data = parse_xml(filename)
        if not data:
            print("[*] Zero hosts identitified as 'Up' or with 'open' ports. "
                  "Use the -u option to display ports that are 'open|filtered'. "
                  "Exiting.")
            exit()
        if args.csv:
            parse_to_csv(data)
        if args.print_all:
            print_data(data)
        

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("-p", "--print_all",
                        help="Displays the IP address and port.", 
                        action="store_true")
    parser.add_argument("-csv", "--csv",
                        nargs='?', const='scan.csv',
                        help="Specify the name of a csv file to write to. "
                             "If the file already exists it will be appended")
    parser.add_argument("-f", "--filename",
                        nargs='*',
                        help="Specify a file containing the output of an nmap "
                             "scan in xml format.")
    args = parser.parse_args()

    if not args.filename:
        parser.print_help()
        print("\n[-] Please specify an input file to parse. "
              "Use -f <nmap_scan.xml> to specify the file\n")
        exit()
    if not args.csv and not args.print_all:
        parser.print_help()
        print("\n[-] Please choose an output option. Use -csv, or -p\n")
        exit()
    csv_name = args.csv
    main()
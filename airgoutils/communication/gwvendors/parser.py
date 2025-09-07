import time
from .minew import BLEParser as minew_BLEParser
# from .moko import BLEParser as moko_BLEParser
from .kkm import BLEParser as kkm_BLEParser
from ..dispatch import print_if_debug
from airgoutils.processing.ioprocess import IOProcess
from airgoutils.constants import Constants
from airgoutils.measure import SniffedData

DEBUG = False
NAME = "Parser"

_BLEParser = { 'minew': minew_BLEParser,
                'kkm': kkm_BLEParser}
class Parser(IOProcess):
    """
    Class Parser
    This class creates a connection to a server with an existing MQTT broker.
    """
    def __init__(self, event, queue, **kwargs):
        super(Parser,self).__init__( event,
                                     input_queue=queue['parser'],
                                     output_queue=queue['listener'],
                                     wait=1e-3)
        self.valid_bases = kwargs.get("valid_bases", [])
        self.valid_bases_set = set(self.valid_bases)
        self.verbose = kwargs.get("verbose", False)
        self.input_queue = queue['parser']
        self.output_queue_queue = queue['listener']

        self.filter_mode = kwargs.get("filter_mode", 0)
        self.return_mode = kwargs.get("return_mode", 0)

        # Initialize filters and maj/min setter according to the configuration
        self.filter_mac = True if self.filter_mode == Constants.FILTER_MACS else False
        self.filter_with_major = True if self.filter_mode == Constants.FILTER_UUID_MAJOR else False
        self.filter_with_uuid = True \
            if self.filter_mode == Constants.FILTER_UUID_MAJOR or self.filter_mode == Constants.FILTER_UUID else False
        self.force_majmin = True \
            if self.filter_mode == Constants.FILTER_MACS and \
               self.return_mode == Constants.RETURN_MAJMIN or self.return_mode == Constants.RETURN_HEXMAJMIN else False
        self.force_min = True \
            if self.filter_mode == Constants.FILTER_MACS and self.return_mode == Constants.RETURN_MIN else False

        self.b_mac_dict = kwargs.get("beacons_dict", {})
        self.majors = kwargs.get("majors", [])
        self.logger = kwargs.get("log_file")
        if not self.logger:
            path = kwargs.get("path", '.')
            self.logger = Logger(ospath.join(path, "logs", "mqtt"))
        self.logger.w(f'[{NAME}] Bases:  {self.valid_bases}')
        self.logger.w(f'[{NAME}] Beacons: Filter: {self.filter_mac} {self.b_mac_dict}')

        # Initialize Parser
        self.parser = { k:_BLEParser[k](**kwargs) for k in ['minew','kkm']}

        self.logger.i("Parser communication instance created")

        if self.verbose:
            print("Communication obj instantiated.")
        self.vendor_message = None
    def process_input(self, queue_data):
        self.vendor_message = queue_data
        return
    def process_output(self):
        vendor, message = self.vendor_message
        self.vendor_message = None
        data = message
        start = time.time()
        try:
            # Parse fix heading
            sniffer_data = data
            # sniffer_data = eval(msg.payload)
            ts, mac, sniffer_data = data = self.parser[vendor].parse_gateway(sniffer_data)
            print_if_debug("message from", mac, "measures:", len(sniffer_data))
            data = SniffedData(ts, mac)
            # Skip message if filtered by base mac
            if self.valid_bases_set and (mac not in self.valid_bases_set):
                print_if_debug("discarded", mac)
                return
            # If the base has seen any BLE device, the BLE is alive, even if we do not see our beacons
            if len(sniffer_data) > 0:
                data.ble_active = True
            for reading in sniffer_data:
                print_if_debug(mac, reading)
                measure = self.parser[vendor].parse_reading(reading)
                if measure:
                    data.add_measure(measure)

            print_if_debug("valid measures", data.num_measures())
            print_if_debug("MQTT parsing time", time.time() - start)
            print_if_debug(f"MQTT: putting in queue {data}")
            self.output_queue.put(data)
            print_if_debug("Adding data to queue, size", self.output_queue.qsize())
        except Exception as e:
            self.logger.w("Unkown message from base")
            self.logger.w(data)
            self.logger.w(e)
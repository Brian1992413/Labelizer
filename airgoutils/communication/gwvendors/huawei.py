import time
from multiprocessing import Queue, Event, Process
from airgoutils.measure import SniffedData, MeasureBLE, Bleset
import socket
from airgoutils.constants import Constants
from airgoutils.communication.socket_receiver import SocketReceiver

DEBUG = False
NAME = 'HUAWEI'
toint = lambda data, o, l: int.from_bytes(data[o:o + l], byteorder='big', signed=False)
def decode_huawei_unit(data, L):
    # 12 18 22 23 24 25 26
    ts = toint(data, 6, 4)
    measure = MeasureBLE(ts)
    measure.type = Constants.ADV
    measure.battery = toint(data, 11, 1)
    measure.rssi = toint(data, 10, 1) - 256
    measure.mac = hex(toint(data, 0, 6))[2:].upper()
    raw = data[26 - 12:26 - 12 + L]
    measure.name = measure.mac
    return measure


def decode_huawei(data, bleset):
    # https://intl.devzone.huawei.com/en/enterprise/campus/lbsBluetoothSolution.html

    # {'ts': 1632237757, 'base': 'E00084F48E20', 'ble_active': False, '_measures': [
    #     {'ts': 1632237762, 'mac': 'AC233FA8C361', 'major': '', 'minor': '', 'rssi': -74, 'battery': 79,
    #      'type': 'adv(info)', 'name': 'AC233FA8C361'},
    #     {'ts': 1632237765, 'mac': 'AC233FA8C52F', 'major': '', 'minor': '', 'rssi': -90, 'battery': 79,
    #      'type': 'adv(info)', 'name': 'AC233FA8C52F'}]}
    measures = []
    if data[0:2] == b'HW':
        sniffer = hex(toint(data, 3, 6))[2:].upper()

        number = toint(data, 11, 1)
        offset = 12
        for n in range(number):
            L = data[offset + 25 - 12]
            data_unit = data[offset: offset + 26 - 12 + L]
            measure_unit = decode_huawei_unit(data_unit, L)
            offset = offset + L + 14
            if bleset.isin(measure_unit.mac):
                measures.append(measure_unit)
        sniffed = SniffedData(measure_unit.ts, sniffer, measures=measures)
    else:
        print('Not Huawei packet')
        sniffed = None
    return sniffed


class HuaweiReceiver(SocketReceiver):
    def __init__(self, event, queue_out, **kwargs):
        b_macs_dict = kwargs.get("beacons_dict", {})
        bleset = Bleset(b_macs_dict.keys())
        period = kwargs.get("period", 1)
        socket_ip_port = kwargs.get("socket_ip_port", ('0.0.0.0', 5000))
        log_file = kwargs.get("log_file")
        super().__init__(event, queue_out, socket_ip_port, decode_huawei, bleset, period, log_file)

# huawei_receiver = HuaweiReceiver(self.get_event, q1,
#                                          socket_id= self.socket,
#                                          beacons_dict=self.tags_all,
#                                          period = 1)
if __name__ == '__main__':
    socket = ("192.168.140.3", 5000)
    an_event = Event()
    output_queue = Queue()
    huawei_socket_mgr = HuaweiReceiver(an_event, output_queue, socket_ip_port=socket)
    huawei_socket = Process(name="Huawei Socket Data Enqueuer", target=huawei_socket_mgr.run)
    huawei_socket.start()


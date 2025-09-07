"""

"""
import paho.mqtt.client as mqtt
import paho.mqtt.publish as pb
import paho.mqtt.subscribe as subscribe
from paho.mqtt import publish
import time
from airgoutils.measure import SniffedData
from airgoutils.logfile.file_logger import Logger
from airgoutils.constants import Constants
from airgoutils.communication.dispatch import DataSender, DataReceiver
import os.path as ospath
from threading import Thread
import pandas as pd
import json
import importlib
import pickle


DEBUG = False
NAME = "MQTT"


class GwMqtt:
    # topics es una lista ['airgo/minew', 'airgo/moko'] donde a los que suscribirse
    def __init__(self, output_queue, host, port=1883, keep_alive=45,
                 topics=None, user=None, pw=None, optional_vendor=None, **kwargs):
        self.Q = output_queue
        self.broker_address = host
        self.port = port
        self.keep_alive = keep_alive
        self.topics = [(topic + '/#', 0) for topic in topics]
        self.optional_vendor = optional_vendor
        self.client = mqtt.Client()
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        # Configure authentication
        self.user = user
        self.password = pw
        self.client.username_pw_set(self.user, self.password)
        self.auth = {'username': self.user,
                     'password': self.password} if self.user else None  # Configure authentication
        self.logger = kwargs.get("log_file")
        if not self.logger:
            path = kwargs.get("path", '.')
            self.logger = Logger(ospath.join(path, "logs", "mqtt"))
        print("MQTT log", self.logger.file)

    def on_connect(self, client, userdata, flags, rc):
        self.logger.i("Conectado al servidor MQTT con resultado de código: " + str(rc))
        client.subscribe(self.topics)
        self.logger.i("Suscrito al topic: " + str(self.topics))

    def on_message(self, client, userdata, msg):
        #self.logger.i("Mensaje recibido en el topic: " + msg.topic + " con contenido: " + msg.payload.decode())
        vendor = msg.topic.split('/')[2]
        if self.optional_vendor:
            vendor = self.optional_vendor
        self.Q.put((vendor, json.loads(msg.payload)))

    def run(self):
        self.logger.i("Conectando a "+self.broker_address+" "+str(self.port))
        self.client.connect(self.broker_address, self.port, self.keep_alive)
        self.client.loop_forever()

def print_if_debug(*args):
    if DEBUG:
        print(args)

class CommunicationMQTT(object):
    """
    Class CommunicationMQTT
    This class creates a connection to a server with an existing MQTT broker.
    """
    def __init__(self, request_queue, host="iot.eclipse.org", port=1883,
                 keep_alive=60, topic=None, user=None, pw=None,
                 vendor='minew', **kwargs):
        """
        Creates the connection to the broker
        :param request_queue: queue to receive the output data
        :param host: IP or name of server
        :param port: port of broker
        :param keep_alive: time to keep a message alive (seconds)
        :param topic: string topic (URL) of where to read/send data
        :param args:
        :param kwargs:
        """

        # open connection to Web Service
        self.queue = request_queue
        self.host = host
        self.port = port
        self.keep_alive = keep_alive

        # Configure authentication
        self.user = user
        self.password = pw
        self.auth = {'username': self.user, 'password': self.password} if self.user else None

        self.topic = topic
        self.vendor = vendor

        # Instantiate mqtt client
        self.mqtt = mqtt.Client()

        # Pass topic and queue to callbacks
        self.mqtt.username_pw_set(self.user, password=self.password)
        self.mqtt.user_data_set(self.queue)

        self.logger = kwargs.get("log_file")
        if not self.logger:
            path = kwargs.get("path", '.')
            self.logger = Logger(ospath.join(path, "logs", "mqtt"))
        print("MQTT log", self.logger.file)
        self.valid_bases = kwargs.get("valid_bases", [])
        self.valid_bases_set = set(self.valid_bases)
        self.verbose = kwargs.get("verbose", False)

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

        self.logger.w(f'[{NAME}] Bases:  {self.valid_bases}')
        self.logger.w(f'[{NAME}] Beacons: Filter: {self.filter_mac} {self.b_mac_dict}')

        gwvendor = importlib.import_module("airgoutils.communication.gwvendors."+vendor)
        self.parse_gateway = gwvendor.parse_gateway
        # Initialize Parser
        self.parser = gwvendor.BLEParser(
            b_macs_dict=self.b_mac_dict,
            vendor=vendor
        )

        self.logger.i("MQTT communication instance created")
        if self.verbose:
            print("Communication obj instantiated.")

    @staticmethod
    def publish_specific_msg(msg, topic, host, port, qos=0):
        print(f'Sending message to {host} on topic {topic}')
        # print(msg. topic,host,port)
        thread = Thread(target=lambda t, m, h, p, q: pb.single(t, payload=m, hostname=h, port=p, qos=q),
                        args=(topic, msg, host, port, qos))
        thread.start()
        thread.join(3)
        return not thread.is_alive()

    def run(self):
        self.logger.i(f'Start callback loop on {self.topic} ({self.host}:{self.port})')
        if self.verbose:
            print(f'Start callback loop on {self.topic} ({self.host}:{self.port})')
        subscribe.callback(callback=self.on_message,
                           topics=self.topic,
                           hostname=self.host,
                           port=self.port,
                           auth=self.auth,
                           userdata=self.queue)
        if self.verbose:
            print('End callback loop')

    def on_message(self, _client, userdata, msg):
        """
        Method to parse messages received from MINEW bases
        :param _client: mqtt client (not used but needed in the method)
        :param userdata: output data queue
        :param msg: message received by the base
        :return: (no return) puts data in userdata queue
        """
        data = msg.payload
        start = time.time()
        try:
            # Parse fix heading
            sniffer_data = eval(data)
            # sniffer_data = eval(msg.payload)
            ts, mac, sniffer_data = self.parse_gateway(sniffer_data)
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

                measure = self.parser.parse_reading(reading)
                if measure:
                    data.add_measure(measure)

            print_if_debug("valid measures", data.num_measures())
            print_if_debug("MQTT parsing time", time.time() - start)
            print_if_debug(f"MQTT: putting in queue {data}")
            userdata.put(data)
            print_if_debug("Adding data to queue, size", userdata.qsize())
        except Exception as e:
            self.logger.w("Unkown message from base")
            self.logger.w(data)
            self.logger.w(e)



    @staticmethod
    def on_mobile_device_observations(_client, userdata, message):
        """
        TODO define the correct parsing method
        Function to parse sniffed BLE data from mobile devices
        :param _client: mqtt client (not used but needed in the method)
        :param userdata: userdata: output data queue
        :param message: received message from mobile device
        :return: (no return) puts data in userdata queue
        """
        # message format {“user”: mac, “BLE”: [list obtained by BLE process (user.read_state())],
        #                 “vector”: [displacement vector obtained by sensor process]}
        # TODO check message type and parse correctly
        msg = message.payload.decode('utf-8')
        # print(msg, userdata)
        try:
            data = json.loads(msg)
            # print(data)
            userdata.put(data)
        except:
            pass

class ReceiverMQTT(DataReceiver):
    def __init__(self, host, port):
        super(ReceiverMQTT, self).__init__(host, port)

    def _receive_data(self, topic):
        message = subscribe.simple(topic, hostname=self.host, port=self.port)
        self.result = message.payload
        pass


class SenderMQTT(DataSender):
    def __init__(self, host, port, topic, user=None, password=None):
        super(SenderMQTT, self).__init__(host, port, topic=topic, user=None, password=None)
        self.topic = topic
        self.auth = {'username': user, 'password': password} if user else None

    def _send_data(self, message):
        try:
            publish.single(topic=self.topic, hostname=self.host, port=self.port, payload=message, qos=1, auth=self.auth)
            self.sent = True
        except Exception as e:
            print(e)
            if self.log:
                self.log.x(e)
        pass

    def send_jsonified_data(self, message, topic):
        """
        Sends, to a speciiable topic, a message after performing a json.dumps over it
        @param message: message to be jsonified and published in topic
        @param topic: topic to publish te info into
        """
        try:
            if DEBUG:
                print(topic, message)
            publish.single(topic=topic, hostname=self.host, port=self.port, payload=json.dumps(message),
                           qos=1, auth=self.auth)
            self.sent = True
        except Exception as e:
            print(e)
            if self.log:
                self.log.x(e)

class NurseSender(DataSender):
    def __init__(self, host, port, user=None, password=None):
        super(NurseSender, self).__init__(host, port, user=None, password=None)
        self.auth = {'username': user, 'password': password} if user else None

    def _send_data(self, message, topic):
        try:
            publish.single(topic=topic, hostname=self.host, port=self.port, payload=message, qos=1, auth=self.auth)
            self.sent = True
        except Exception as e:
            print(e)
            if self.log:
                self.log.x(e)
        pass

class WrongMokoMessageException(Exception):
    pass


if __name__ == "__main__":
    from multiprocessing import Queue
    N = NurseSender('test.mosquitto.org', 1883)
    N.send('Mensaje','airgonurses/')
    a=1

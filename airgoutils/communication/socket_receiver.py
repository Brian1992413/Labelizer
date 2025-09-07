# -*- coding: utf-8 -*-
"""
Created on Thu May 13 14:46:54 2021
@author: AIRFI
"""
import time
import socket

DEBUG = False
NAME = 'SOCKET_RECEIVER'


class SocketReceiver(object):
    def __init__(self, event, queue_out, socket_ip_port, decoder, bleset, period, log_file):
        # socket = ('192.168.140.3',5000)
        self.Q = queue_out
        self.socket_ip_port = socket_ip_port
        self.stop_event = event
        self.period = period
        self.decoder = decoder
        self.logger = log_file

        self.bleset = bleset
        self.sniffed = {}
        self.socket = None
        self.setup()

    def setup(self):

        if DEBUG:
            print(f"Binding socket to {self.socket_ip_port}")
            self.logger.d(f"Binding socket to {self.socket_ip_port}")
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(self.socket_ip_port)
        self.sniffed = {}  # dict de SniffedData

    def run(self):
        # se añaden los SniffedData de los diferentes sensores en un diccionario
        # cada period se encolan los SniffedData
        past = time.time()
        if DEBUG:
            print(f"SOCKET STARTED RUNNING: {self.socket}")
        while not self.stop_event.is_set():
            try:
                data, addr = self.socket.recvfrom(1480)
                if DEBUG:
                    print(f"SOCKET DATA RECIEVED from {addr}:\n")
                    self.logger.w(f"SOCKET DATA RECIEVED from {addr}")
                sniffed = self.decoder(data, self.bleset)
                if DEBUG:
                    print(f"SOCKET: putting in queue: {sniffed}")
                if sniffed is not None:
                    if sniffed.num_measures() > 0:
                        sniffed.ble_active = True
                    self.Q.put(sniffed)
            except self.socket.error:
                # TODO log error self.socket.error
                try:
                    self.socket.close()
                except:
                    pass
                time.sleep(5)
                self.setup()
        return


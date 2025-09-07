import abc
import json
from threading import Thread
# from ..prediction import Prediction, Location
import pickle
import base64

DEBUG = False
FAKE_RUN = False


class Serializer:
    def serialize(self, data):
        # convert the object to a byte array using pickle.dumps
        byte_array = pickle.dumps(data)
        # encode the byte array to a string using base64.b64encode
        #encoded_string = base64.b64encode(byte_array).decode()
        return byte_array

    def deserialize(self, encoded_string):
        # decode the string to a byte array using base64.b64decode
        #byte_array = base64.b64decode(encoded_string.encode()
        # convert the byte array to an object using pickle.loads
        data = pickle.loads(encoded_string)
        return data

def print_if_debug(*args):
    if DEBUG:
        print(args)

class DataSender(object):
    def __init__(self, host, port, **kwargs):
        self.host = host
        self.port = port
        self.log = kwargs.get("logger", None)
        self.sent = False
        pass

    def send(self, data, *args):
        if DEBUG:
            print(type(data))
        if FAKE_RUN:
            print(data)
            return

        self.sent = False
        t = Thread(target=self._send_data, args=(data, *args))
        # self.pool.append(t)
        t.run()
        # t.start()
        # t.join(5)  # wait 5 seconds (max timeout)
        # return self.sent
        pass

    @abc.abstractmethod
    def _send_data(self, *args):
        return NotImplementedError


class DataReceiver(object):
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.result = None
        self.thread = None
        pass

    def receive(self, *args):
        self.thread = Thread(target=self._receive_data, args=args)
        self.thread.start()
        self.thread.join()
        return self.result

    @abc.abstractmethod
    def _receive_data(self, *args):
        return NotImplementedError

if __name__ == "__main__":
    S = Serializer()
    import pandas as pd
    df = pd.DataFrame([[0,1],[2,3]],columns=['a','b'])
    data =('calls',df)
    enc = S.serialize(data)
    dec = S.deserialize(enc)
    param, df1 = dec
    print(df1)
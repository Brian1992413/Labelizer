import hl7
from hl7.client import MLLPClient
from ..processing.asynctask import Task
from multiprocessing import Manager
from .dispatch import DataSender, DataReceiver
from datetime import datetime

# from threading import RLock

DEBUG = True


class CommunicationHL7:
    def __init__(self, host, port, persistence=False):
        self.host = host
        self.port = port
        self._manager = Manager()
        self.pending_messages = self._manager.list()
        self.store_messages = persistence
        self.ith = lambda n: {"st": 1, "nd": 2, "rd": 3}.get(n, "th")
        pass

    def build_message(self, hc_num, surgery_code, area, timestamp, name, surname1="", surname2=""):
        """
        Build message for Puigvert. Contains information about a state or area change.
        example message:
        MSH|^~\&|airfi|192.168.0.221|as400||20200506115257000||ADT^A02^ADT_A02|18545653|P|2.6|||AL|NE
        EVN|A02|20200506115257000|||
        PID||1030240|1030240||ATALAYA PALMA^SERGI||||
        PV1|||BQ^^DES3205|||||||||||||||||||||||||||||||||||||||||||||||30063397||

        :param hc_num: Clinical History number of the patient
        :param surgery_code: Unique surgery ID of the patient
        :param area: area ID of the patient
        :param timestamp: timestamp of the message
        :param name: Name of the patient
        :param surname1: (optional) 1st Surname
        :param surname2: (optional) 2nd Surname
        :return:
        """
        timestamp = timestamp.strftime("%Y%m%d%H%M%S")
        now = datetime.now()
        micro = str(int(now.microsecond / 1e3))
        # msh = 'MSH|^~\&|airfi|192.168.0.221|as400||' + timestamp + "||ADT^A02^ADT_A02|" + micro + "|P|2.6|||AL|NE\r"
        # evn = "EVN|A02|" + timestamp + "|||\r"
        # pid = "PID||" + surgery_code + "|" + surgery_code + "|\r"
        # pv1 = "PV1|||^^" + area + "|\r"

        # TODO: review PV1|||BQ is name of area?
        hl7_message = f"MSH|^~\&|airfi|192.168.0.221|as400||{timestamp}||ADT^A02^ADT_A02|{micro}|P|2.6|||AL|NE\r" \
                      f"EVN|A02|{timestamp}|||\r" \
                      f"PID||{hc_num}|{hc_num}||{surname1}^{name}^{surname2}|||\r" \
                      f"PV1|||BQ^^{area}|||||||||||||||||||||||||||||||||||||||||||||||{surgery_code}||\r"
        # return msh + evn + pid + pv1
        return hl7_message

    def send_message(self, message):
        if isinstance(message, str):
            try:
                message = hl7.parse(message)
            except:
                print("Not a valid HL7 format", message)
        if self.store_messages:
            self.pending_messages.append(str(message))
            t = Task(0, self._client_send_pending)
        else:
            t = Task(0, self._client_send, str(message))
        t.start()

    def _client_send(self, msg):
        try:
            print("Attempting connection to server")
            with MLLPClient(self.host, self.port) as client:
                try:
                    client.send_message(msg)
                except Exception:
                    print("Error sending message")
                    return False
        except Exception:
            print("Error stablishing connection HL7")
            return False
        return True

    def _client_send_pending(self):
        print(len(self.pending_messages), "messages pending to be sent.")
        for i in range(len(self.pending_messages)):
            print(f"attempt to send {i + 1}{self.ith(i + 1)} message")
            msg = self.pending_messages[i]
            if self._client_send(msg):
                self.pending_messages.pop(i)


class SenderHL7(DataSender):
    def __init__(self, host, port):
        super(SenderHL7, self).__init__(host, port)
        self.url = "http://" + self.host + ':' + str(self.port) + '/'
        self.client = CommunicationHL7(self.host, self.port)
        pass

    def _send_data(self, nhc, code, area, ts, name, sur1, sur2):
        if DEBUG:
            print(f"sending HL7 message to {self.url} ({code, area, ts})")
        try:
            message = self.client.build_message(nhc, code, area, ts, name, sur1, sur2)
            print(message)
            self.client.send_message(message)
        except Exception as e:
            print(e)

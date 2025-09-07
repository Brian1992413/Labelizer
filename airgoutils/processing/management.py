import os
import signal
from multiprocessing import Process
from multiprocessing import Event
# from threading import Event
from .ioprocess import IOProcess


DEBUG = True

TIMEOUT = 3


class ProcessManager(object):
    """
    ProcessManager class
    This object handles several processes at once, keeping them in a dictionary.

    You can add processes to the manager using add (the parameter must be a multiprocessing.Process instance)
    or add_process (passing the runnable callback of the process).

    To run all the processes at once, call start_all function.
    To stop all of them at once, call stop_all function.

    """
    def __init__(self):
        self.stop_event = Event()

        self.original_sigint = signal.getsignal(signal.SIGINT)
        signal.signal(signal.SIGINT, self.terminate_and_exit)
        for sig in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM):
            signal.signal(sig, self.terminate_and_exit)

        self.processes = dict()

    def add(self, p):
        assert isinstance(p, Process)
        self.processes[p.name] = p

    def start_all(self):
        for name, p in self.processes.items():
            if DEBUG:
                print('starting', name)
            p.start()

    def stop_all(self, timeout=TIMEOUT):
        if not self.stop_event.is_set():
            if DEBUG:
                print("STOP")
            self.stop_event.set()
        assert isinstance(timeout, int)
        for name, p in self.processes.items():
            if not p.is_alive():
                continue
            if DEBUG:
                print(f"joining {name}...")
            p.join(timeout)
            if p.is_alive():
                p.terminate()
                if p.is_alive():
                    os.kill(p.pid, 9)
                    if DEBUG:
                        print(name, "KILLED")
                else:
                    if DEBUG:
                        print(name, 'TERMINATED')

            else:
                if DEBUG:
                    print(name, 'STOPPED')

    def get_event(self):
        return self.stop_event

    def terminate_and_exit(self, signum, _frame):
        """
        Signal kill callback that sets stop event flag so processes end properly
        :param signum:
        :param _frame:
        """
        if not self.stop_event.is_set():
            self.stop_event.set()
            if DEBUG:
                print("Process Manager", "EXIT", signum)
                print("process manager event", self.stop_event, self.stop_event.is_set())


class Manager(object):
    def __init__(self):
        self.pmanager = ProcessManager()
        self.stop_event = self.pmanager.get_event()
        self.setup()

    def add(self, p):
        """
        @type  p: IOProcess
        """
        assert isinstance(p, IOProcess)
        self.pmanager.add(p.as_process())

    def add_process(self, name=None, callback=None):
        """
        @param name: name of the process used in prints
        @param callback: function to be passed. We need the function itself, not the call to the function
        @type name: str
        @type callback: function
        """
        assert callback is not None
        if name is not None:
            p = Process(name=name, target=callback)
        else:
            p = Process(target=callback)
        self.pmanager.add(p)

    def get_event(self):
        return self.pmanager.get_event()

    def setup(self):
        pass

    def start(self):
        self.pmanager.start_all()
        pass

    def wait(self, time=None):
        if time is not None:
            self.stop_event.wait(timeout=time)
        else:
            self.stop_event.wait()

    def end(self, timeout=None):
        if timeout is not None:
            self.pmanager.stop_all(timeout=timeout)
        else:
            self.pmanager.stop_all()

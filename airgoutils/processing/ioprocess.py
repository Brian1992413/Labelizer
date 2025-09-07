"""

"""

import abc
from multiprocessing import Queue
from multiprocessing import Process
from multiprocessing import Event
# from threading import Event
import time
import pandas as pd
DEBUG = False

SLEEP_TIME = 0.1

class  IOProcess(object):
    """
    Input/Output Process abstract class

    This class implements a process which will run endlessly until a given event is set by the user.
    The process uses shared queues to send/receive data to/from other processes sharing the same instance of the queues.

    Any class inheriting IOProcess must implement the following methods:
    - setup(): executed one time before loop
    - finish(): executed one time after loop breaks (stop event set)

    optional methods:
    if the input queue is not None:
    - process_input(queue_data): executed in the loop every time there's data in the input queue
    if the output queue is not None:
    - process_output(): executed in the loop, puts data in the output queue

    Make sure to implement at least one of the optional methods.

    """

    def __init__(self, event, input_queue=None, output_queue=None, *args, **kwargs):
        self.name = kwargs.get("name", None)
        # assert isinstance(event, Event)
        self.stop_event = event
        q = Queue()
        if input_queue is not None:
            assert isinstance(input_queue, type(q))
        self.input_queue = input_queue

        if output_queue is not None:
            assert isinstance(output_queue, type(q))
        self.output_queue = output_queue

        self.wait_time = kwargs.get("wait", SLEEP_TIME)
        del q

    def run(self):
        """
        Main method to start the process.
        """
        try:
            self.setup()
        except Exception as e:
            print(self.name, "aborting setup")
            self.__abort__(e)

        while not self.stop_event.is_set():
            try:
                self.__loop__()
                # self.stop_event.wait(self.wait_time)
            except Exception as e:
                print(self.name, "aborting running loop")
                self.__abort__(e)

        self.finish()
        pass

    def __loop__(self):
        # start_loop = time.time()
        if self.input_queue is not None:
            if DEBUG:
                print(self.name, "waiting for data in queue")
            # data = self.input_queue.get(block=False)
            # if data:
            #     self.process_input(data)
            self.process_input(self.input_queue.get())
            # start = time.time()
            # if not self.input_queue.empty():
            #     self.process_input(self.input_queue.get())
            # print("IOProcess get time", time.time() - start)

        if self.output_queue is not None:
            data = self.process_output()
            if data is not None:
                self.output_queue.put(data)

        # print("IOProcess end loop", time.time() - start_loop)

    def __abort__(self, exception):
        self.stop_event.set()
        self.on_abort(exception)

    @abc.abstractmethod
    def setup(self):
        return NotImplemented

    @abc.abstractmethod
    def process_input(self, queue_data):
        return NotImplemented

    @abc.abstractmethod
    def process_output(self):
        return NotImplemented

    @abc.abstractmethod
    def finish(self):
        return NotImplemented

    @abc.abstractmethod
    def on_abort(self, cause=None):
        pass

    def as_process(self):
        """
        Function to
        :return: process
        """
        if self.name is not None:
            return Process(name=self.name, target=self.run)
        return Process(target=self.run)


class Producer(IOProcess):
    """
    Producer class

    This class is a simplification of an IOProcess which only uses the output queue, so it just implements the
    process_output method, putting the generated data into the queue.

    """

    def __init__(self, stop_event, out_queue, *args, **kwargs):
        super(Producer, self).__init__(event=stop_event, output_queue=out_queue, *args, **kwargs)
        pass

    def setup(self, *args, **kwargs):
        print("Producer: setup")
        if DEBUG:
            print("Producer: producer event", self.stop_event)
        pass

    def finish(self, *args, **kwargs):
        print("Producer: ended")
        pass

    @abc.abstractmethod
    def produce(self):
        return NotImplemented

    def process_output(self):
        return self.produce()

    def process_input(self, queue_data):
        return NotImplemented


class Consumer(IOProcess):
    """
    Consumer class

    This class is a simplification of an IOProcess which only uses the input queue, so it just implements the
    process_input method, processing the data dropped from the queue.
    """

    def __init__(self, stop_event, in_queue, *args, **kwargs):
        super(Consumer, self).__init__(event=stop_event, input_queue=in_queue, *args, **kwargs)
        pass

    def setup(self, *args, **kwargs):
        print("Consumer: setup")
        if DEBUG:
            print("Consumer: consumer event", self.stop_event)
        pass

    def finish(self, *args, **kwargs):
        print("Consumer: ended")
        pass

    @abc.abstractmethod
    def consume(self, data):
        return NotImplemented

    def process_input(self, queue_data):
        self.consume(queue_data)

    def process_output(self):
        return NotImplemented


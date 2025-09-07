"""

"""

from threading import Timer


class Task(object):
    def __init__(self, initial_delay, callback, *args, **kwargs):
        self.timer = None
        self.initial_delay = initial_delay
        self.args = args
        self.kwargs = kwargs
        self.callback = callback
        self.timer = Timer(self.initial_delay,
                           self.callback,
                           args=self.args,
                           kwargs=self.kwargs)

    def start(self):
        assert self.timer is not None
        try:
            self.timer.start()
        except RuntimeError as e:
            print(e)

    def stop(self):
        self.timer.cancel()


class RepeatTask(Task):
    def __init__(self, initial_delay, repeat_after, callback, *args, **kwargs):
        super().__init__(initial_delay, callback, *args, **kwargs)
        self.repeat_delay = repeat_after
        self.timer = Timer(self.initial_delay,
                           self._repeat_callback)

    def _repeat_callback(self):
        self.callback(*self.args, **self.kwargs)
        self.timer = Timer(self.repeat_delay, self._repeat_callback)
        self.start()

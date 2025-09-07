

class PredictionModel:
    def __init__(self, name, **kwargs):
        assert isinstance(name, str)
        self.name = name
        self.use_max = None
        self.rssi_min = None
        self.rssi_max = None
        self.window = None
        self.use_idxmax = None
        # Check if logger is available
        try:
            self.logger = kwargs["logger"]
        except KeyError:
            self.logger = None

    def set_preprocessed_config(self, use_max, rssi_min, rssi_max, window, **kwargs):
        self.use_max = use_max
        self.rssi_min = rssi_min
        self.rssi_max = rssi_max
        self.window = window
        self.use_idxmax = kwargs.get('use_idxmax', False)


    def predict(self, observations):
        raise NotImplementedError("Subclasses should implement this!")

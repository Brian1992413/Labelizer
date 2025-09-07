# -*- coding: utf-8 -*-
"""
Created on Mon Nov 25 17:14:57 2019

@author: Airfi
"""
import numpy as np
import pickle
import pandas as pd

from .PredictionModel import PredictionModel


class Model(PredictionModel):
    def __init__(self, name, **kwargs):
        # Super initializes the name and the logger
        super().__init__(name, **kwargs)
        # Try to read the needed parameters and fails if these are not available
        try:
            with open(self.name + '.pdb', 'rb') as fpdb:
                config_dict = pickle.load(fpdb)
            self.model = config_dict['classifier']
            self.center_rssi = config_dict['center_rssi']
            self.var_rssi = config_dict['var_rssi']
            self.scaler = config_dict['scaler']

            if self.logger is not None:
                self.logger.i("PDB file %s read successfully." % self.model_file)
        except ValueError as e:
            if self.logger is not None:
                self.logger.x(e)
            raise
        except KeyError as e:
            if self.logger is not None:
                self.logger.x(e)
            raise

        use_max = True
        rssi_min = config_dict['rssi_min']
        rssi_max = None
        window = config_dict.get('window', None)
        super().set_preprocessed_config(use_max, rssi_min, rssi_max, window)

        # Can Ruti Patch
        self.change_base_order = config_dict.get('change_base_order', None)

    def scale(self, x):
        return (x - self.center_rssi) / self.var_rssi

    @staticmethod
    def save(folder, name, model, rssi_min=-85, rssi_max=None, scaler=None, sniffers=None, center_rssi=None, var_rssi=None, window=None):
        config_dict = {'rssi_min': rssi_min, 'rssi_max': rssi_max, 'scaler': scaler, 'classifier': model,
                       'sniffers': sniffers, 'center_rssi': center_rssi, 'var_rssi': var_rssi, 'window': window}
        with open(folder + name + '.pdb', 'wb') as handle:
            pickle.dump(config_dict, handle)
            
    def transform(self, observation):
        if self.scaler is not None:
            sc = self.scaler.transform(observation)
        elif self.center_rssi and self.var_rssi:
            sc = self.scale(observation)
        else:
            sc = observation
        return sc

    def predict(self, observations):
        if observations.empty:
            return
        if self.change_base_order:
            observations = self.change_base_order_function(observations)
        tags = observations.index

        observations = self.transform(observations)
        try:
            y = self.model.predict(observations)
            p = self.model.predict_proba(observations).max(axis=1)
        except AttributeError:
            y = self.model(observations)
            p = np.ones((len(y), ))
        locations_predicted = np.vstack((tags, y, p)).T
        return locations_predicted

    def change_base_order_function(self, observations):
        return observations[observations.columns[self.change_base_order]]

if __name__ == "__main__":

    model = '/dades/calibrations/data/canRuti/models/pdb_20191127-174633'
    ca = Model(model)

    valid_bases=['S'+str(i) for i in range(81)]
    obs = (np.ones((21, 81)) * -45)
    tag = [*['T1'] * 7, *['T2'] * 7, *['T3'] * 7]
    df_window = pd.DataFrame(data=obs, columns=valid_bases)
    df_window['TAG'] = pd.Series(tag)
    r = ca.predict(df_window)
    print(r)
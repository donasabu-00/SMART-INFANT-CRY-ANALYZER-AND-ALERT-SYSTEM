import librosa
import librosa.feature
import numpy as np
import traceback

file_path = 'hungry/02c3b725-26e4-4a2c-9336-04ddc58836d9-1430726196216-1.7-m-04-hu.wav'
try:
    audio, sample_rate = librosa.load(file_path, res_type='kaiser_fast') 
    mfccs = librosa.feature.mfcc(y=audio, sr=sample_rate, n_mfcc=40)
    mfccs_mean = np.mean(mfccs.T, axis=0) 
    print("Success:", mfccs_mean.shape)
except Exception as e:
    traceback.print_exc()

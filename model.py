import os
import librosa
import librosa.feature
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import joblib

MODEL_PATH = 'classifier.joblib'
SCALER_PATH = 'scaler.joblib'

# The 5 classes to predict
CLASSES = ['hungry', 'belly_pain', 'discomfort', 'tired', 'noise']
# If dataset has other names, we will map them here
CLASS_MAP = {
    'hungry': 'hungry',
    'belly_pain': 'belly_pain',
    'discomfort': 'discomfort',
    'tired': 'tired',
    'noise': 'noise'
}

def extract_features(file_path):
    try:
        # Load audio file
        audio, sample_rate = librosa.load(file_path) 
        # Trim leading and trailing silence
        audio, _ = librosa.effects.trim(audio)
        # Extract MFCCs
        mfccs = librosa.feature.mfcc(y=audio, sr=sample_rate, n_mfcc=40)
        # Take the mean and std of mfccs to use as features
        mfccs_mean = np.mean(mfccs.T, axis=0) 
        mfccs_std = np.std(mfccs.T, axis=0)
        return np.hstack((mfccs_mean, mfccs_std))
    except Exception as e:
        print(f"Error encountered: {e} - {file_path}")
        return None

def train_model(dataset_path='.'):
    features = []
    labels = []
    
    print("Extracting features...")
    for class_name in CLASSES:
        class_dir = os.path.join(dataset_path, class_name)
        if not os.path.isdir(class_dir):
            print(f"Directory not found: {class_dir}")
            continue
            
        for file_name in os.listdir(class_dir):
            if file_name.endswith('.wav'):
                file_path = os.path.join(class_dir, file_name)
                data = extract_features(file_path)
                if data is not None:
                    features.append(data)
                    labels.append(class_name)
                    
    if not features:
        print("No training data found.")
        return False
        
    X = np.array(features)
    y = np.array(labels)
    
    print("Scaling features...")
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    print("Training model...")
    # Initialize Random Forest Classifier
    clf = RandomForestClassifier(n_estimators=100, random_state=42)
    clf.fit(X_scaled, y)
    
    print(f"Model trained with accuracy: {clf.score(X_scaled, y):.2f}")
    
    # Save model and scaler
    joblib.dump(clf, MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)
    print("Model and scaler saved.")
    return True

def predict_cry(file_path):
    # Load model and scaler
    if not os.path.exists(MODEL_PATH) or not os.path.exists(SCALER_PATH):
        print("Model or scaler not found. Training model now...")
        # attempt to train on current dir
        if not train_model('.'):
            return "Unknown"
        
    clf = joblib.load(MODEL_PATH)
    scaler = joblib.load(SCALER_PATH)
    
    # Extract features for prediction
    features = extract_features(file_path)
    if features is None:
        return "Error extracting features"
        
    # Scale features
    features_scaled = scaler.transform([features])
    
    # Predict
    prediction = clf.predict(features_scaled)
    # Get probability
    probabilities = clf.predict_proba(features_scaled)[0]
    max_prob = max(probabilities) * 100
    
    predicted_class = prediction[0]
    if predicted_class == 'noise':
        return "Unable to recognize", max_prob
    
    return predicted_class, max_prob

if __name__ == '__main__':
    train_model()

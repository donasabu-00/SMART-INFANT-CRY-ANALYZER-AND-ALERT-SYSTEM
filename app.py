import os
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from database import db, User, BabyProfile, CryRecord, Milestone, Vaccine, Photo
import joblib

app = Flask(__name__)
app.config['SECRET_KEY'] = 'supersecretkey123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///infant_cry.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')

db.init_app(app)

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'audio'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'photos'), exist_ok=True)

with app.app_context():
    db.create_all()

# --- Routes ---

@app.route('/')
def landing():
    return render_template('landing.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email address already exists', 'error')
            return redirect(url_for('register'))

        new_user = User(username=username, email=email, password_hash=generate_password_hash(password, method='scrypt'))
        db.session.add(new_user)
        db.session.commit()
        
        # Log in automatically after registration
        session['user_id'] = new_user.id
        session['username'] = new_user.username
        
        flash('Registration successful!', 'success')
        return redirect(url_for('setup_profile'))
        
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        remember = True if request.form.get('remember') else False

        user = User.query.filter_by(email=email).first()

        if not user or not check_password_hash(user.password_hash, password):
            flash('Please check your login details and try again.', 'error')
            return redirect(url_for('login'))

        # Log in the user by storing in session
        session['user_id'] = user.id
        session['username'] = user.username
        
        # Check if they have a baby profile
        baby = BabyProfile.query.filter_by(user_id=user.id).first()
        if not baby:
            return redirect(url_for('setup_profile'))
            
        return redirect(url_for('dashboard'))
        
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    return redirect(url_for('landing'))

@app.route('/dashboard')
def dashboard():
    if not session.get('user_id'): return redirect(url_for('login'))
    user_id = session.get('user_id')
    baby = BabyProfile.query.filter_by(user_id=user_id).first()
    recent_cries = CryRecord.query.filter_by(user_id=user_id).order_by(CryRecord.date.desc(), CryRecord.time.desc()).limit(3).all()
    
    # Fetch data for dashboard cards
    from datetime import datetime
    now = datetime.now().date()
    vaccines_due = Vaccine.query.filter_by(user_id=user_id, status='Pending').filter(Vaccine.due_date >= now).order_by(Vaccine.due_date.asc()).limit(3).all()
    recent_milestones = Milestone.query.filter_by(user_id=user_id).order_by(Milestone.date.desc()).limit(3).all()
    
    return render_template('dashboard.html', baby=baby, recent_cries=recent_cries, vaccines_due=vaccines_due, recent_milestones=recent_milestones)

@app.route('/setup_profile', methods=['GET', 'POST'])
def setup_profile():
    if not session.get('user_id'): return redirect(url_for('login'))
    
    if request.method == 'POST':
        from datetime import datetime
        name = request.form.get('name')
        try:
            birth_date = datetime.strptime(request.form.get('birth_date'), "%Y-%m-%d").date()
        except:
            birth_date = datetime.now().date()
            
        weight = request.form.get('weight')
        gender = request.form.get('gender')
        
        baby = BabyProfile.query.filter_by(user_id=session['user_id']).first()
        if not baby:
            baby = BabyProfile(user_id=session['user_id'], name=name, birth_date=birth_date, weight=weight, gender=gender)
            db.session.add(baby)
        else:
            baby.name = name
            baby.birth_date = birth_date
            baby.weight = weight
            baby.gender = gender
        
        db.session.commit()
        flash('Baby profile saved!', 'success')
        return redirect(url_for('dashboard'))
        
    return render_template('setup_profile.html')

@app.route('/milestones')
def milestones():
    return render_template('milestones.html')

@app.route('/vaccines')
def vaccines():
    if not session.get('user_id'): return redirect(url_for('login'))
    user_id = session.get('user_id')
    
    # Initialize standard vaccines if none exist
    existing = Vaccine.query.filter_by(user_id=user_id).first()
    if not existing:
        from datetime import datetime, timedelta
        now = datetime.now().date()
        standard_vaccines = [
            ("BCG (Tuberculosis)", now + timedelta(days=1)),
            ("OPV 0 (Oral Polio)", now + timedelta(days=1)),
            ("Hepatitis B 1", now + timedelta(days=1)),
            ("DTwP 1 (Diphtheria, Tetanus, Pertussis)", now + timedelta(days=42)),
            ("IPV 1 (Injectable Polio)", now + timedelta(days=42))
        ]
        for name, due in standard_vaccines:
            v = Vaccine(user_id=user_id, name=name, due_date=due, status='Pending')
            db.session.add(v)
        db.session.commit()
        
    vaccine_list = Vaccine.query.filter_by(user_id=user_id).order_by(Vaccine.due_date.asc()).all()
    return render_template('vaccines.html', vaccines=vaccine_list)

@app.route('/api/vaccine/done/<int:vaccine_id>', methods=['POST'])
def mark_vaccine_done(vaccine_id):
    if not session.get('user_id'): return jsonify({'success': False})
    v = Vaccine.query.filter_by(id=vaccine_id, user_id=session.get('user_id')).first()
    if v:
        v.status = 'Done'
        db.session.commit()
    return redirect(url_for('vaccines'))

@app.route('/api/vaccine/undone/<int:vaccine_id>', methods=['POST'])
def mark_vaccine_undone(vaccine_id):
    if not session.get('user_id'): return jsonify({'success': False})
    v = Vaccine.query.filter_by(id=vaccine_id, user_id=session.get('user_id')).first()
    if v:
        v.status = 'Pending'
        db.session.commit()
    return redirect(url_for('vaccines'))

@app.route('/gallery')
def gallery():
    if not session.get('user_id'): return redirect(url_for('login'))
    photos = Photo.query.filter_by(user_id=session.get('user_id')).order_by(Photo.upload_date.desc()).all()
    return render_template('gallery.html', photos=photos)

@app.route('/api/photo/upload', methods=['POST'])
def upload_photo():
    import uuid
    if 'photo' not in request.files: return jsonify({'error': 'No file'})
    file = request.files['photo']
    if file.filename == '': return jsonify({'error': 'No file'})
    
    filename = f"{uuid.uuid4().hex}.jpg"
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'photos', filename)
    file.save(file_path)
    
    if session.get('user_id'):
        new_photo = Photo(user_id=session['user_id'], image_path=f"uploads/photos/{filename}")
        db.session.add(new_photo)
        db.session.commit()
    return jsonify({'success': True})

@app.route('/api/photo/delete/<int:photo_id>', methods=['POST'])
def delete_photo(photo_id):
    if not session.get('user_id'): return jsonify({'success': False})
    photo = Photo.query.filter_by(id=photo_id, user_id=session.get('user_id')).first()
    if photo:
        try:
            full_path = os.path.join(app.root_path, 'static', photo.image_path)
            if os.path.exists(full_path):
                os.remove(full_path)
        except Exception as e:
            print(f"Error deleting photo file: {e}")
        db.session.delete(photo)
        db.session.commit()
    return jsonify({'success': True})

@app.route('/history')
def history():
    if not session.get('user_id'): return redirect(url_for('login'))
    cries = CryRecord.query.filter_by(user_id=session['user_id']).order_by(CryRecord.date.desc(), CryRecord.time.desc()).all()
    return render_template('history.html', cries=cries)

@app.route('/api/analyze', methods=['POST'])
def analyze_audio():
    from model import predict_cry
    import uuid
    
    if 'audio_data' not in request.files:
        return jsonify({'error': 'No file part'})
        
    file = request.files['audio_data']
    if file.filename == '':
        return jsonify({'error': 'No selected file'})
        
    if file:
        filename = f"{uuid.uuid4().hex}.wav"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'audio', filename)
        
        # Browsers send webm or ogg blobs depending on the OS. Save it temporarily.
        temp_path = file_path + ".tmp"
        file.save(temp_path)
        
        try:
            import imageio_ffmpeg
            import subprocess
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
            # Convert webm/ogg to wav using ffmpeg
            subprocess.run([ffmpeg_exe, '-y', '-i', temp_path, file_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except Exception as e:
            print(f"Error converting audio to wav via ffmpeg: {e}")
            if os.path.exists(temp_path):
                os.rename(temp_path, file_path)

        # Predict
        reason, confidence = predict_cry(file_path)
        
        # Save to DB
        if session.get('user_id'):
            from datetime import datetime
            now = datetime.now()
            record = CryRecord(
                user_id=session['user_id'],
                date=now.date(),
                time=now.time(),
                reason=reason,
                audio_path=f"uploads/audio/{filename}"
            )
            db.session.add(record)
            db.session.commit()
        
        return jsonify({'reason': reason, 'confidence': f"{confidence:.1f}%"})

if __name__ == '__main__':
    app.run(debug=True, port=5000)

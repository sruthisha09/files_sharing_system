from flask import Flask, render_template, request, redirect, session, send_from_directory
import os
from datetime import datetime
import uuid

from werkzeug.security import generate_password_hash, check_password_hash

from config import Config
from models import db, User, File, Share

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)


# ---------------- HOME ---------------- #
@app.route('/')
def home():
    return render_template('index.html')


# ---------------- REGISTER ---------------- #
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            username = request.form.get('username')
            password = request.form.get('password')
            email = request.form.get('email')

            if not username or not password or not email:
                return render_template(
                    'register.html',
                    error="All fields are required.",
                    form_data={'username': username or '', 'email': email or ''}
                )

            existing_user = User.query.filter_by(username=username).first()
            if existing_user:
                return render_template(
                    'register.html',
                    error="Username already exists.",
                    form_data={'username': username, 'email': email}
                )

            user = User(
                username=username,
                password=generate_password_hash(password),
                email=email
            )

            db.session.add(user)
            db.session.commit()

            return redirect('/login')

        except Exception as e:
            return render_template(
                'register.html',
                error=f"Error: {str(e)}",
                form_data={'username': request.form.get('username', ''), 'email': request.form.get('email', '')}
            )

    return render_template('register.html', form_data={'username': '', 'email': ''})


# ---------------- LOGIN ---------------- #
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if not username or not password:
            return render_template(
                'login.html',
                error="Username and password are required.",
                form_data={'username': username or ''}
            )

        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            session['user'] = user.username
            return redirect('/upload')

        return render_template(
            'login.html',
            error="Invalid username or password.",
            form_data={'username': username}
        )

    return render_template('login.html', form_data={'username': ''})


# ---------------- LOGOUT ---------------- #
@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/')


# ---------------- UPLOAD ---------------- #
@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if 'user' not in session:
        return redirect('/login')

    if request.method == 'POST':
        if 'file' not in request.files:
            return "No file selected"

        file = request.files['file']

        if file.filename == '':
            return "No file selected"

        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)

        new_file = File(
            filename=file.filename,
            owner=session['user'],
            created_at=str(datetime.now()),
            uuid=str(uuid.uuid4()),
            is_public=False
        )

        db.session.add(new_file)
        db.session.commit()

        return redirect('/dashboard')

    return render_template('upload.html')


# ---------------- DASHBOARD ---------------- #
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/login')

    my_files = File.query.filter_by(owner=session['user']).all()

    shares = Share.query.filter_by(shared_with=session['user']).all()
    shared_files = []
    for item in shares:
        file = File.query.get(item.file_id)
        if file:
            shared_files.append(file)

    return render_template(
        'dashboard.html',
        my_files=my_files,
        shared_files=shared_files
    )


# ---------------- DOWNLOAD ---------------- #
@app.route('/download/<filename>')
def download(filename):
    if 'user' not in session:
        return redirect('/login')

    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)


# ---------------- DELETE ---------------- #
@app.route('/delete/<int:id>')
def delete(id):
    if 'user' not in session:
        return redirect('/login')

    file = File.query.get(id)

    if not file:
        return "File not found"

    if file.owner != session['user']:
        return "Unauthorized"

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)

    if os.path.exists(filepath):
        os.remove(filepath)

    db.session.delete(file)
    db.session.commit()

    return redirect('/dashboard')


# ---------------- SHARE ---------------- #
@app.route('/share/<int:file_id>', methods=['GET', 'POST'])
def share(file_id):
    if 'user' not in session:
        return redirect('/login')

    file = File.query.get(file_id)

    if not file:
        return "File not found"

    if file.owner != session['user']:
        return "Unauthorized"

    users = User.query.filter(User.username != session['user']).all()
    shared_usernames = [item.shared_with for item in Share.query.filter_by(file_id=file_id).all()]

    if request.method == 'POST':
        username = request.form.get('username')

        if not username:
            return render_template(
                'share.html',
                users=users,
                file=file,
                shared_usernames=shared_usernames,
                error="Select a user to share this file."
            )

        selected_user = User.query.filter_by(username=username).first()
        if not selected_user:
            return render_template(
                'share.html',
                users=users,
                file=file,
                shared_usernames=shared_usernames,
                error="Selected user does not exist."
            )

        existing_share = Share.query.filter_by(file_id=file_id, shared_with=username).first()
        if existing_share:
            return render_template(
                'share.html',
                users=users,
                file=file,
                shared_usernames=shared_usernames,
                error=f"{username} already has access to this file."
            )

        new_share = Share(
            file_id=file_id,
            shared_with=username
        )

        db.session.add(new_share)
        db.session.commit()

        shared_usernames = [item.shared_with for item in Share.query.filter_by(file_id=file_id).all()]
        return render_template(
            'share.html',
            users=users,
            file=file,
            shared_usernames=shared_usernames,
            message=f"File shared successfully with {username}."
        )

    return render_template(
        'share.html',
        users=users,
        file=file,
        shared_usernames=shared_usernames
    )


# ---------------- SHARED FILES ---------------- #
@app.route('/shared')
def shared_files():
    if 'user' not in session:
        return redirect('/login')

    shares = Share.query.filter_by(shared_with=session['user']).all()

    files = []
    for item in shares:
        file = File.query.get(item.file_id)
        if file:
            files.append(file)

    return render_template('shared.html', files=files)


# ---------------- UUID ACCESS ---------------- #
@app.route('/file/<file_uuid>')
def access_file(file_uuid):
    file = File.query.filter_by(uuid=file_uuid).first()

    if not file:
        return "File not found"

    if file.is_public:
        return send_from_directory(app.config['UPLOAD_FOLDER'], file.filename)

    if 'user' not in session:
        return redirect('/login')

    share = Share.query.filter_by(
        file_id=file.id,
        shared_with=session['user']
    ).first()

    if share:
        return send_from_directory(app.config['UPLOAD_FOLDER'], file.filename)

    return "Access denied"


# ---------------- MAKE PUBLIC ---------------- #
@app.route('/make_public/<int:id>')
def make_public(id):
    if 'user' not in session:
        return redirect('/login')

    file = File.query.get(id)

    if not file:
        return "File not found"

    if file.owner != session['user']:
        return "Unauthorized"

    file.is_public = True
    db.session.commit()

    return redirect('/dashboard')


# ---------------- RUN ---------------- #
if __name__ == '__main__':
    with app.app_context():
        db.create_all()

    app.run(debug=True)

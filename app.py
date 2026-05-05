from flask import Flask, render_template, request, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
import uuid

# Initialize app
app = Flask(__name__)
app.secret_key = "quiz_secret_key"

# Database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///quiz.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize SQLAlchemy
db = SQLAlchemy(app)

# ======= Database Model =======
class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(200), nullable=False)
    option1 = db.Column(db.String(100), nullable=False)
    option2 = db.Column(db.String(100), nullable=False)
    option3 = db.Column(db.String(100), nullable=False)
    option4 = db.Column(db.String(100), nullable=False)
    correct_answer = db.Column(db.String(100), nullable=False)

class Host(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(50), nullable=False)


class Participant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    score = db.Column(db.Integer, default=0)

# ======= Create database =======
with app.app_context():
    db.create_all()

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/host_login', methods=['GET', 'POST'])
def host_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        host = Host.query.filter_by(username=username, password=password).first()
        if host:
            session['host_logged_in'] = True
            return redirect(url_for('admin_panel'))
        else:
            return "Invalid login credentials!"
    return render_template('host_login.html')

@app.route('/register_host', methods=['GET', 'POST'])
def register_host():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        new_host = Host(username=username, password=password)
        db.session.add(new_host)
        db.session.commit()
        return redirect(url_for('host_login'))
    return render_template('register_host.html')

# ======= ADMIN PANEL =======

@app.route('/admin')
def admin_panel():
    if not session.get('host_logged_in'):
        return redirect(url_for('host_login'))
    questions = Question.query.all()
    participants = Participant.query.all()
    return render_template('admin.html', questions=questions, participants=participants)

@app.route('/generate_quiz_link')
def generate_quiz_link():
    if not session.get('host_logged_in'):
        return redirect(url_for('host_login'))

    unique_id = str(uuid.uuid4())[:8]
    quiz_link = url_for('participant_login', quiz_id=unique_id, _external=True)
    return f"""
    <h2>Share this link with participants:</h2>
    <a href='{quiz_link}'>{quiz_link}</a><br><br>
    <a href='{url_for('admin_panel')}'>⬅ Back to Admin Panel</a>
    """

@app.route('/add', methods=['GET', 'POST'])
def add_question():
    """Add new question"""
    if request.method == 'POST':
        q = request.form['question']
        o1 = request.form['option1']
        o2 = request.form['option2']
        o3 = request.form['option3']
        o4 = request.form['option4']
        ans = request.form['correct_answer']

        new_question = Question(
            question=q,
            option1=o1,
            option2=o2,
            option3=o3,
            option4=o4,
            correct_answer=ans
        )

        db.session.add(new_question)
        db.session.commit()
        return redirect(url_for('admin_panel'))

    return render_template('add_question.html')

@app.route('/delete/<int:id>')
def delete_question(id):
    """Delete question"""
    q = Question.query.get_or_404(id)
    db.session.delete(q)
    db.session.commit()
    return redirect(url_for('admin_panel'))

@app.route('/participant_login', methods=['GET', 'POST'])
def participant_login():
    if request.method == 'POST':
        name = request.form['name']
        session['participant_name'] = name
        session['score'] = 0
        session['current_q'] = 1

        participant = Participant(name=name)
        db.session.add(participant)
        db.session.commit()

        return redirect(url_for('show_question', id=1))
    return render_template('participant_login.html')

@app.route('/quiz', methods=['GET', 'POST'])
def start_quiz():
    """Start the quiz from the first question"""
    session['score'] = 0
    session['current_q'] = 1
    return redirect(url_for('show_question', id=1))


@app.route('/question/<int:id>')
def show_question(id):
    """Show a specific question by ID"""
    question = Question.query.get(id)
    if not question:
        return redirect(url_for('result'))
    return render_template('question.html', question=question)




@app.route('/result')
def result():
    name = session.get('participant_name', 'Guest')
    score = session.get('score', 0)

    participant = Participant.query.filter_by(name=name).first()
    if participant:
        participant.score = score
        db.session.commit()
    total_questions = Question.query.count()

    return render_template('result.html', name=name, score=score,total=total_questions)

@app.route('/submit_answer', methods=['POST'])
def submit_answer():
    selected = request.form.get('answer', '').strip().lower()
    qid = int(request.form['question_id'])
    question = Question.query.get(qid)

    if not question:
        return redirect(url_for('result'))
    
    print(f"\n=== Checking Answer for Q{qid} ===")
    print(f"Selected: {selected}")
    print(f"Correct: {question.correct_answer}")
    print(f"Score before checking: {session.get('score', 0)}")

    correct = question.correct_answer.strip().lower()
    if selected == correct:
        session['score'] = session.get('score', 0) + 1
        session.modified = True  # ensure update

    print(f"Score after checking: {session.get('score', 0)}")

    next_question = Question.query.filter(Question.id > qid).order_by(Question.id.asc()).first()

    if next_question:
        # Go to next question
        return redirect(url_for('show_question', id=next_question.id))
    else:
        # ✅ Render result directly to avoid losing the last score update
        name = session.get('participant_name', 'Guest')
        total_questions = Question.query.count()
        score = session.get('score', 0)

        participant = Participant.query.filter_by(name=name).first()
        if participant:
            participant.score = score
            db.session.commit()

        return render_template('result.html', name=name, score=score, total=total_questions)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

if __name__ == '__main__':
    app.run(debug=True)
from flask import Flask, request, jsonify, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
migrate = Migrate(app, db)


# --- MODEL ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    status = db.Column(db.String(20), default="active")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "status": self.status
        }


# --- VALIDATOR ---
def validate_user_data(data):
    if not isinstance(data, dict):
        return False, {"error": "Request body must be a JSON object."}

    name = data.get("name", "").strip()
    if not name:
        return False, {"error": "Name is required and cannot be empty."}

    email = data.get("email", "").strip()
    if not email:
        return False, {"error": "Email is required and cannot be empty."}

    status = data.get("status", "active").strip()
    if status not in ("active", "inactive", "suspended"):
        return False, {"error": "Status must be active, inactive, or suspended."}

    return True, {"name": name, "email": email, "status": status}


# --- ROUTES ---

@app.route('/')
def home():
    return redirect(url_for('get_users'))


@app.route('/users', methods=['GET'])
def get_users():
    users = User.query.all()
    return jsonify([u.to_dict() for u in users]), 200


@app.route('/users/<int:id>', methods=['GET'])
def get_user(id):
    user = User.query.get_or_404(id)
    return jsonify(user.to_dict()), 200


@app.route('/users', methods=['POST'])
def create_user():
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Request body must be valid JSON."}), 400

    is_valid, result = validate_user_data(data)
    if not is_valid:
        return jsonify(result), 400

    # Prevent duplicate emails
    if User.query.filter_by(email=result["email"]).first():
        return jsonify({"error": "A user with that email already exists."}), 409

    user = User(name=result["name"], email=result["email"], status=result["status"])
    db.session.add(user)
    db.session.commit()
    return jsonify(user.to_dict()), 201


@app.route('/users/<int:id>', methods=['PUT'])
def update_user(id):
    user = User.query.get_or_404(id)
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Request body must be valid JSON."}), 400

    is_valid, result = validate_user_data(data)
    if not is_valid:
        return jsonify(result), 400

    # Prevent updating to an email that is already taken by someone else
    existing_user = User.query.filter_by(email=result["email"]).first()
    if existing_user and existing_user.id != id:
        return jsonify({"error": "A user with that email already exists."}), 409

    user.name = result["name"]
    user.email = result["email"]
    user.status = result["status"]
    db.session.commit()
    return jsonify(user.to_dict()), 200


@app.route('/users/<int:id>', methods=['DELETE'])
def delete_user(id):
    user = User.query.get_or_404(id)
    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": "User deleted successfully."}), 200


if __name__ == '__main__':
    app.run(debug=True)
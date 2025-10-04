from flask import Flask,redirect,url_for,request,flash,render_template,session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import or_
from flask_wtf import FlaskForm
from wtforms import StringField,PasswordField,IntegerField,SubmitField,SelectField,FileField
from wtforms.validators import DataRequired,Email,Length
from werkzeug.security import generate_password_hash,check_password_hash
from werkzeug.utils import secure_filename
from flask_migrate import Migrate
from PIL import Image
import os,uuid
app=Flask(__name__)
app.config['SECRET_KEY']='my_secret_key'
app.config['SQLALCHEMY_DATABASE_URI']='sqlite:///site.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS']=False
app.config['UPLOAD_FOLDER']='static/uploads'
db=SQLAlchemy(app)
migrate=Migrate(app,db)
class Profile(db.Model):
    id=db.Column(db.Integer,primary_key=True,nullable=False)
    name=db.Column(db.String(20),nullable=False)
    age=db.Column(db.Integer,nullable=False)
    email=db.Column(db.String(200),unique=True,nullable=False)
    password=db.Column(db.String(200),nullable=False)
    role=db.Column(db.String(50),nullable=False)
    status=db.Column(db.String(50),default="Pending")
    photo=db.Column(db.String(200),nullable=True)
    issue=db.Column(db.String(200),nullable=True)
    work=db.Column(db.String(200),nullable=True)
class SignupForm(FlaskForm):
    name=StringField('Name',validators=[DataRequired()])
    age=IntegerField('Age',validators=[DataRequired()])
    email=StringField('Email',validators=[DataRequired(),Email()])
    password=PasswordField('Password',validators=[DataRequired(),Length(min=6)])
    role=SelectField('Role',choices=[('doctor','Doctor'),('patient','Patient'),('staff','Staff'),('admin','Admin')],validators=[DataRequired()])
    photo=FileField('Photo')
    issue=StringField('Issue')
    work=StringField('Work')
    submit=SubmitField('Sign Up')
class LoginForm(FlaskForm):
    email=StringField('Email',validators=[DataRequired(),Email()])
    password=PasswordField('Password',validators=[DataRequired()])
    submit=SubmitField('Login')
class AdminSignupForm(FlaskForm):
    name=StringField('Name',validators=[DataRequired()])
    age=IntegerField('Age',validators=[DataRequired()])
    email=StringField('Email',validators=[DataRequired(),Email()])
    password=PasswordField('Password',validators=[DataRequired(),Length(min=6)])
    photo=FileField('Photo')
    submit=SubmitField('Sign Up')
class AdminLoginForm(FlaskForm):
    email=StringField('Email',validators=[DataRequired(),Email()])
    password=PasswordField('Password',validators=[DataRequired()])
    submit=SubmitField('Login')
class UpdateForm(FlaskForm):
    photo=FileField('Photo')
    name=StringField('Name',validators=[DataRequired()])
    email=StringField('Email',validators=[DataRequired()])
    age=IntegerField('Age',validators=[DataRequired()])
    role=StringField('Role',validators=[DataRequired()])
    work=StringField('Work')
    issue=StringField('Issue')
    submit=SubmitField('Update')
def get_current_user():
    user_id=session.get("u")
    if user_id: return db.session.get(Profile,user_id)
    return None
def save_photo(photo):
    if not photo: 
        return None
    if not os.path.exists(app.config['UPLOAD_FOLDER']): 
        os.makedirs(app.config['UPLOAD_FOLDER'])
    filename=secure_filename(photo.filename)
    ext=os.path.splitext(filename)[1]
    unique_name=str(uuid.uuid4())+ext
    filepath=os.path.join(app.config['UPLOAD_FOLDER'],unique_name)
    img=Image.open(photo)
    if img.mode in ("RGBA","P"): 
        img=img.convert("RGB")
    img.thumbnail((300,300))
    img.save(filepath)
    return unique_name
def admin_only():
    if "role" not in session or session["role"].lower()!="admin":
        flash("Admins only!","danger")
        return False
    return True
@app.route("/")
def home(): 
    return render_template('index.html',user=get_current_user())
@app.route('/sign_up',methods=['GET','POST'])
def sign_up():
    form=SignupForm()
    if form.validate_on_submit():
        if Profile.query.filter_by(email=form.email.data).first():
            flash("Account exists, login!","warning")
            return redirect(url_for("login"))
        hashed_pw=generate_password_hash(form.password.data)
        role=form.role.data.lower()
        status="Approved" if role=="admin" else "Pending"
        photo_filename=save_photo(form.photo.data)
        user=Profile(name=form.name.data,age=form.age.data,email=form.email.data,password=hashed_pw,role=role,status=status,photo=photo_filename,issue=form.issue.data,work=form.work.data)
        db.session.add(user)
        db.session.commit()
        flash("Signup request sent, wait for approval.","info")
        return redirect(url_for("login"))
    return render_template("signup.html",form=form,user=get_current_user())
@app.route("/login",methods=["GET","POST"])
def login():
    form=LoginForm()
    if form.validate_on_submit():
        user=Profile.query.filter_by(email=form.email.data).first()
        if not user or not check_password_hash(user.password,form.password.data):
            flash("Invalid credentials!","danger")
            return redirect(url_for("login"))
        if user.status!="Approved":
            flash(f"Your request is {user.status}, wait for admin approval.","warning")
            return redirect(url_for("login"))
        session["u"]=user.id
        session["role"]=user.role
        flash("Login successful!","success")
        return redirect(url_for("dashboard"))
    return render_template("login.html",form=form,user=get_current_user())
@app.route('/dashboard')
def dashboard():
    user=get_current_user()
    if not user:
        flash("Please login first.","warning")
        return redirect(url_for("login"))
    return render_template("dashboard.html",user=user)
@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out successfully.","success")
    return redirect(url_for("login"))
@app.route('/delete_request')
def delete_request():
    user=get_current_user()
    if not user:
        flash("Please login first","warning")
        return redirect(url_for("login"))
    if user.status=="Pending Delete":
        flash("Delete request already pending.","info")
        return redirect(url_for("dashboard"))
    user.status="Pending Delete"
    db.session.commit()
    flash("Delete request sent to admin.","info")
    return redirect(url_for("dashboard"))
@app.route('/update_profile',methods=['GET','POST'])
def update_profile():
    user=get_current_user()
    if not user:
        flash("Please login first.","warning")
        return redirect(url_for("login"))
    form=UpdateForm(obj=user)
    if form.validate_on_submit():
        if form.photo.data:
            photo_name=save_photo(form.photo.data)
            user.photo=photo_name
        user.name=form.name.data
        user.email=form.email.data
        user.age=form.age.data
        user.work=form.work.data
        user.issue=form.issue.data
        db.session.commit()
        flash("Profile updated successfully!", "success")
        return redirect(url_for("dashboard"))
    return render_template("update_profile.html",form=form,user=user)
@app.route('/admin/sign_up',methods=['GET','POST'])
def admin_sign_up():
    form=AdminSignupForm()
    if form.validate_on_submit():
        if Profile.query.filter_by(email=form.email.data,role="admin").first():
            flash("Admin exists!","warning")
            return redirect(url_for('admin_login'))
        hashed_pw=generate_password_hash(form.password.data)
        photo_filename=save_photo(form.photo.data)
        admin=Profile(name=form.name.data,age=form.age.data,email=form.email.data,password=hashed_pw,role="admin",status="Approved",photo=photo_filename)
        db.session.add(admin)
        db.session.commit()
        flash("Admin account created!","success")
        return redirect(url_for('admin_login'))
    return render_template("admin_sign_up.html",form=form,user=get_current_user())
@app.route('/admin/login',methods=['GET','POST'])
def admin_login():
    form=AdminLoginForm()
    if form.validate_on_submit():
        user=Profile.query.filter_by(email=form.email.data,role='admin').first()
        if not user or not check_password_hash(user.password,form.password.data):
            flash("Invalid admin credentials!","danger")
            return redirect(url_for('admin_login'))
        session["u"]=user.id
        session["role"]=user.role
        flash("Admin login successful!","success")
        return redirect(url_for('view_requests'))
    return render_template('admin_login.html',form=form,user=get_current_user())
@app.route('/admin/logout')
def admin_logout():
    session.clear() 
    flash("Admin logged out.","success")
    return redirect(url_for("login"))
@app.route('/admin/requests')
def view_requests():
    if not admin_only(): 
        return redirect(url_for("login"))
    doctors=Profile.query.filter_by(role="doctor",status="Pending").all()
    patients=Profile.query.filter_by(role="patient",status="Pending").all()
    staff=Profile.query.filter_by(role="staff",status="Pending").all()
    delete_users=Profile.query.filter_by(status="Pending Delete").all()
    return render_template("admin_requests.html",doctors=doctors,patients=patients,staff=staff,delete_users=delete_users,user=get_current_user())
@app.route('/admin/all_users')
def admin_all_users():
    if not admin_only(): 
        return redirect(url_for("login"))
    doctors=Profile.query.filter_by(role="doctor").all()
    patients=Profile.query.filter_by(role="patient").all()
    staff=Profile.query.filter_by(role="staff").all()
    return render_template("admin_all_users.html",doctors=doctors,patients=patients,staff=staff,user=get_current_user())
@app.route('/admin/approve/<int:req_id>')
def approve_request(req_id):
    if not admin_only(): return redirect(url_for("login"))
    req=Profile.query.get_or_404(req_id)
    if req.status=="Pending":
        req.status="Approved"
        db.session.commit()
        flash(f'{req.name} approved.','success')
    return redirect(url_for('view_requests'))
@app.route('/admin/reject/<int:req_id>')
def reject_request(req_id):
    if not admin_only(): return redirect(url_for("login"))
    req=Profile.query.get_or_404(req_id)
    if req.status=="Pending":
        req.status="Rejected"
        db.session.commit()
        flash(f'{req.name} rejected.','danger')
    return redirect(url_for('view_requests'))
@app.route('/admin/approve_delete/<int:user_id>')
def approve_delete(user_id):
    if not admin_only(): return redirect(url_for("login"))
    user=Profile.query.get_or_404(user_id)
    if user.status=="Pending Delete":
        db.session.delete(user)
        db.session.commit()
        flash(f"{user.name} account deleted.","success")
    return redirect(url_for("view_requests"))
@app.route('/admin/reject_delete/<int:user_id>')
def reject_delete(user_id):
    if not admin_only(): return redirect(url_for("login"))
    user=Profile.query.get_or_404(user_id)
    if user.status=="Pending Delete":
        user.status="Approved"
        db.session.commit()
        flash(f"{user.name} delete request rejected.","danger")
    return redirect(url_for("view_requests"))
@app.route('/admin/search',methods=['GET','POST'])
def admin_search():
 if not admin_only():
    return redirect(url_for("login"))
 query=request.args.get("q","").strip()
 doctors=patients=staff=[]
 if query:
    doctors=Profile.query.filter(Profile.role=="doctor",or_(Profile.name.ilike(f"%{query}%"),Profile.email.ilike(f"%{query}%"))).all()
    patients=Profile.query.filter(Profile.role=="patient",or_(Profile.name.ilike(f"%{query}%"),Profile.email.ilike(f"%{query}%"))).all()
    staff=Profile.query.filter(Profile.role=="staff",or_(Profile.name.ilike(f"%{query}%"),Profile.email.ilike(f"%{query}%"))).all()
    return render_template("admin_all_users.html",doctors=doctors,patients=patients,staff=staff,user=get_current_user(),query=query)
if __name__=='__main__':
    with app.app_context():
        db.create_all()
        if Profile.query.filter_by(role='admin').first() is None:
            hashed_pw=generate_password_hash("admin123")
            first_admin=Profile(name="Admin",age=30,email="admin@example.com",password=hashed_pw,role="admin",status="Approved")
            db.session.add(first_admin)
            db.session.commit()
    app.run(debug=True)

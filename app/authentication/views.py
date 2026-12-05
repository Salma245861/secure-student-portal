import io
import base64
import pyotp
import qrcode

from flask import flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from werkzeug.security import check_password_hash, generate_password_hash

from app import db

from ..models import User
from . import auth
from .forms import LoginForm, RegisterForm, MfaCodeForm, NationalIdForm
from ..crypto import encrypt_text, decrypt_text
from ..decorators import admin_required


@auth.before_app_request
def before_request():
    excluded_endpoints = ["auth.userLogin", "auth.userSignUp", "static", "auth.mfaVerify"]
    if not current_user.is_authenticated and request.endpoint not in excluded_endpoints:
        return redirect(url_for("auth.userLogin"))
    if current_user.is_authenticated and current_user.role.name in ["ADMIN", "Lecturer"] and not current_user.mfa_enabled:
        if request.endpoint not in ["auth.mfaSetup", "auth.logout", "static"]:
            return redirect(url_for("auth.mfaSetup"))


@auth.route("/base", methods=["POST", "GET"])
@login_required
def base():
    return render_template("layout.html")


@auth.route("/admin/signup", methods=["POST", "GET"])
@admin_required
def userSignUp():
  
    reg_form = RegisterForm()
    if request.method == 'POST':
      print( reg_form.fname.data,
       reg_form.lname.data,
         reg_form.email.data,
        reg_form.role.data,
        reg_form.password.data,
        reg_form.username.data)
      if reg_form.validate_on_submit():
        print('anything')
        fname = reg_form.fname.data
        lname = reg_form.lname.data
        email = reg_form.email.data
        role = reg_form.role.data
        password = reg_form.password.data
        username = reg_form.username.data
        hash_password = generate_password_hash(password)
        user = User(fname=fname, lname=lname, email=email, password=hash_password, role_id=role, username=username)
        db.session.add(user)
        db.session.commit()
        flash('Account created successfully. Admin will approve your account in 10 to 30 min', 'success')
        return redirect(url_for('auth.userLogin'))
      else:
       
        for field, errors in reg_form.errors.items():
             print("somrthing")
             
             flash(f'Form validation failed. Please check your input.{field,errors}', 'danger')
        return redirect(url_for("auth.userSignUp"))
      print("something_else")
    return render_template('admin/signup.html', form=reg_form, title="User signup")


def redirect_by_role(user):
    if user.role.name == "Lecturer":
        return redirect(url_for("lecturer.home"))
    elif user.role.name == "User":
        return redirect(url_for("main.studentdashboard"))
    elif user.role.name == "ADMIN":
        return redirect(url_for("admin.adminDashboard"))
    return "invalid role"

# Landing page User login
@auth.route("/login", methods=["GET", "POST"])
def userLogin():
    log_form = LoginForm()
    if request.method == "POST" and log_form.validate_on_submit():
        # Form submitted and validated successfully
        email = log_form.email.data
        password = log_form.password.data
        user = User.query.filter_by(email=email).first()
        if user is not None and check_password_hash(user.password, password):
            if user.mfa_enabled:
                session["mfa_user_id"] = user.id
                return redirect(url_for("auth.mfaVerify"))
            login_user(user)
            return redirect_by_role(user)
        else:
            flash("Error ocurred")
    return render_template('login/login.html', form=log_form, title = 'System Login')



# Logout function
@auth.route("/logout")
def logout():
    logout_user()
    return redirect(url_for("auth.userLogin"))


@auth.route("/mfa/setup", methods=["GET", "POST"])
@login_required
def mfaSetup():
    form = MfaCodeForm()
    if not current_user.mfa_secret:
        current_user.mfa_secret = pyotp.random_base32()
        db.session.commit()
    totp = pyotp.TOTP(current_user.mfa_secret)
    if form.validate_on_submit():
        if totp.verify(form.code.data, valid_window=1):
            current_user.mfa_enabled = True
            db.session.commit()
            flash("MFA is now enabled on your account", "success")
            return redirect(url_for("auth.mfaSetup"))
        else:
            flash("Wrong code, please try again", "danger")
    uri = totp.provisioning_uri(name=current_user.email, issuer_name="SOY University")
    img = qrcode.make(uri)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    qr_image = base64.b64encode(buffer.getvalue()).decode()
    return render_template("login/mfa_setup.html", form=form, qr_image=qr_image, enabled=current_user.mfa_enabled, title="Set up MFA")


@auth.route("/mfa/verify", methods=["GET", "POST"])
def mfaVerify():
    user_id = session.get("mfa_user_id")
    if user_id is None:
        return redirect(url_for("auth.userLogin"))
    user = db.session.get(User, user_id)
    if user.mfa_failed >= 5:
        session.pop("mfa_user_id")
        flash("Account locked after 5 wrong codes. Please contact the admin.")
        return redirect(url_for("auth.userLogin"))
    form = MfaCodeForm()
    if form.validate_on_submit():
        totp = pyotp.TOTP(user.mfa_secret)
        if totp.verify(form.code.data, valid_window=1):
            user.mfa_failed = 0
            db.session.commit()
            session.pop("mfa_user_id")
            login_user(user)
            return redirect_by_role(user)
        else:
            user.mfa_failed = user.mfa_failed + 1
            db.session.commit()
            if user.mfa_failed < 5:
                flash(f"Wrong code, {5 - user.mfa_failed} tries left")
            return redirect(url_for("auth.mfaVerify"))
    return render_template("login/mfa_verify.html", form=form, title="Enter MFA code")


@auth.route("/national-id", methods=["GET", "POST"])
@login_required
def nationalId():
    form = NationalIdForm()
    if form.validate_on_submit():
        current_user.national_id_enc = encrypt_text(form.national_id.data)
        db.session.commit()
        flash("National ID saved (encrypted)", "success")
        return redirect(url_for("auth.nationalId"))
    national_id = None
    if current_user.national_id_enc:
        national_id = decrypt_text(current_user.national_id_enc)
    return render_template("login/national_id.html", form=form, national_id=national_id, title="National ID")
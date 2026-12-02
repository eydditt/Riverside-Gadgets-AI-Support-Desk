
import streamlit as st
import auth


# ==========================================
# EMAIL VERIFICATION PAGE
# ==========================================

def show_verification_page(token):

    st.title("Verify Email Address")

    st.info(
        "Set your password to complete "
        "your account verification."
    )

    with st.form("verification_form", clear_on_submit=True):

        password = st.text_input(
            "Password",
            type="password"
        )

        confirm = st.text_input(
            "Confirm password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Verify Account",
            use_container_width=True
        )

    if submitted:

        if password != confirm:
            st.error("Passwords do not match.")
            return

        success, message = auth.verify_email(
            token,
            password
        )

        if success:

            st.query_params.clear()
            st.session_state.clear()
            st.session_state["auth_message"] = message
            st.rerun()

        else:
            st.error(message)

    if st.button("Back to Login"):

        st.query_params.clear()
        st.rerun()


# ==========================================
# PASSWORD RESET PAGE
# ==========================================

def show_reset_page(token):

    st.title("Reset Password")

    st.info(
        "Enter your new password. "
        "It must contain at least 15 characters."
    )

    with st.form("reset_form", clear_on_submit=True):

        password = st.text_input(
            "New password",
            type="password"
        )

        confirm = st.text_input(
            "Confirm new password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Reset Password",
            use_container_width=True
        )

    if submitted:

        if password != confirm:
            st.error("Passwords do not match.")
            return

        success, message = auth.reset_password(
            token,
            password
        )

        if success:

            st.query_params.clear()
            st.session_state.clear()
            st.session_state["auth_message"] = message
            st.rerun()

        else:
            st.error(message)

    if st.button("Back to Login"):

        st.query_params.clear()
        st.rerun()


# ==========================================
# LOGIN PAGE
# ==========================================

def show_login():

    st.subheader("Welcome back")

    with st.form("login_form", clear_on_submit=True):

        email = st.text_input("Email address")

        password = st.text_input(
            "Password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Sign In",
            use_container_width=True
        )

    if submitted:

        success, message, token = auth.login_user(
            email,
            password
        )

        if success:

            st.session_state.clear()

            st.session_state["session_token"] = token

            st.query_params.clear()

            st.rerun()

        else:
            st.error(message)


# ==========================================
# ACCOUNT REGISTRATION
# ==========================================

def show_registration():

    st.subheader("Create your account")

    with st.form("register_form", clear_on_submit=True):

        email = st.text_input("Email address")

        password = st.text_input(
            "Password",
            type="password"
        )

        confirm = st.text_input(
            "Confirm password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Create Account",
            use_container_width=True
        )

    if submitted:

        if password != confirm:

            st.error("Passwords do not match.")
            return

        success, message = auth.register_user(
            email,
            password
        )

        if success:

            try:

                auth.send_verification_email(email)

                st.success(
                    "Account created successfully. "
                    "Please check your email to verify "
                    "your account."
                )

            except auth.gmail_tool.MailError:

                st.warning(
                    "Account created, but email delivery "
                    "failed. Please request another "
                    "verification email."
                )

        else:
            st.error(message)

    with st.expander("Resend verification email"):

        with st.form("resend_form", clear_on_submit=True):

            resend_email = st.text_input(
                "Registered email address"
            )

            resend = st.form_submit_button(
                "Resend Verification Link"
            )

        if resend:

            try:

                success, message = (
                    auth.send_verification_email(
                        resend_email
                    )
                )

                if success:
                    st.success(message)
                else:
                    st.error(message)

            except auth.gmail_tool.MailError:

                st.error(
                    "Unable to process the email request."
                )


# ==========================================
# FORGOT PASSWORD
# ==========================================

def show_forgot_password():

    st.subheader("Forgot your password?")

    st.write(
        "Enter your registered email address "
        "to request a password reset link."
    )

    with st.form("forgot_form", clear_on_submit=True):

        email = st.text_input("Email address")

        submitted = st.form_submit_button(
            "Send Reset Link",
            use_container_width=True
        )

    if submitted:

        try:

            success, message = (
                auth.request_password_reset(email)
            )

            if success:
                st.success(message)
            else:
                st.error(message)

        except auth.gmail_tool.MailError:

            st.info(
                "If eligible, a password reset link "
                "will be sent to your email."
            )

    st.caption(
        "Password reset links expire after 30 minutes."
    )


# ==========================================
# MAIN AUTHENTICATION PAGE
# ==========================================

def show_auth_page():

    st.title("Riverside Gadgets")
    st.caption("Customer Support Portal")

    message = st.session_state.pop(
        "auth_message",
        None
    )

    if message:
        st.success(message)

    login_tab, register_tab, forgot_tab = st.tabs(
        [
            "Login",
            "Create Account",
            "Forgot Password"
        ]
    )

    with login_tab:
        show_login()

    with register_tab:
        show_registration()

    with forgot_tab:
        show_forgot_password()


# ==========================================
# AUTHENTICATION GATE
# ==========================================

def require_auth():

    # Handle email verification links
    verify_token = st.query_params.get(
        "verify_token"
    )

    # Handle password reset links
    reset_token = st.query_params.get(
        "reset_token"
    )

    # Recovery pages must not retain private state
    if verify_token or reset_token:

        old_token = st.session_state.get(
            "session_token"
        )

        if old_token:
            auth.logout_user(old_token)
            st.session_state.clear()

        if verify_token:
            show_verification_page(verify_token)

        else:
            show_reset_page(reset_token)

        st.stop()

    # Retrieve existing session
    session_token = st.session_state.get(
        "session_token"
    )

    # Validate session against PostgreSQL
    user = auth.validate_session(session_token)

    if user is None:

        if session_token:
            st.session_state.clear()

        show_auth_page()

        st.stop()

    return user


# ==========================================
# LOGOUT BUTTON
# ==========================================

def show_logout():

    if st.sidebar.button(
        "Logout",
        use_container_width=True
    ):

        session_token = st.session_state.get(
            "session_token"
        )

        if session_token:
            auth.logout_user(session_token)

        st.session_state.clear()

        st.query_params.clear()

        st.rerun()

"""Riverside Gadgets: shared login, customer chat and staff workspace."""
import logging
import ui_theme as ui
import streamlit as st
import auth
import account_service as accounts
import ticket_service as tickets
import workflow_service as workflow

st.set_page_config(page_title='Riverside Gadgets | AI Support',page_icon='🛡️',layout='wide')
ui.apply()
logger=logging.getLogger('supportdesk')


def report_error(exc):
    # Avoid logging customer content or credentials.
    logger.warning('Request failed: %s',type(exc).__name__)
    st.error('Unable to complete this request. Please contact support or check the server configuration.')


def privacy_notice():
    with st.expander('Privacy notice / Notis privasi'):
        st.write('**English:** We use your email, order reference and support messages to authenticate you, verify order ownership, respond to requests and maintain support records. Relevant, minimized request content may be processed by an external AI provider; email is sent via Gmail. Staff can access cases for support purposes. Do not provide passwords, verification codes, identity numbers or payment card information in chat. You may request access or correction through support, or delete your customer account in Account Settings. Separate order records may be retained for legitimate transaction obligations. This is a classroom prototype; use test data only.')
        st.write('**Bahasa Melayu:** Kami menggunakan e-mel, rujukan pesanan dan mesej sokongan anda untuk pengesahan, semakan pemilikan pesanan, menjawab permintaan dan menyimpan rekod sokongan. Kandungan permintaan yang diminimumkan mungkin diproses oleh penyedia AI luaran; e-mel dihantar melalui Gmail. Kakitangan boleh mengakses kes untuk tujuan sokongan. Jangan masukkan kata laluan, kod pengesahan, nombor kad pengenalan atau butiran kad pembayaran dalam ruang sembang. Anda boleh meminta akses atau pembetulan melalui sokongan, atau memadam akaun pelanggan melalui Tetapan Akaun. Rekod pesanan berasingan mungkin disimpan untuk kewajipan transaksi yang sah. Ini ialah prototaip latihan; gunakan data ujian sahaja.')


def navigate(page):
    st.session_state['auth_page']=page
    st.rerun()


def logout():
    token=st.session_state.get('session_token')
    if token:
        auth.logout_user(token)
    st.session_state.clear()
    st.query_params.clear()
    st.rerun()


def recovery_page(token,legacy=False):
    ui.brand()
    ui.hero('ACCOUNT SECURITY', 'Verify account' if legacy else 'Reset password', 'Choose a new password to securely access your Riverside account.')
    with st.form('password_recovery'):
        p=st.text_input('New password (15–128 characters)',type='password',max_chars=128)
        c=st.text_input('Confirm password',type='password',max_chars=128)
        go=st.form_submit_button('Confirm',type='primary',use_container_width=True)
    if go:
        try:
            accounts.check_password(p)
            if p!=c:
                raise ValueError('Passwords do not match.')
            ok,msg=(auth.verify_email(token,p) if legacy else auth.reset_password(token,p))
            if ok:
                st.query_params.clear()
                st.session_state.clear()
                st.session_state['auth_notice']=msg
                st.rerun()
            else:
                st.error(msg)
        except ValueError as e:
            st.error(str(e))
        except Exception as e:
            report_error(e)
    if st.button('Return to login'):
        st.query_params.clear()
        navigate('Login')


def login_page():
    ui.brand()
    left,right=st.columns([1,1.15],gap='large')
    with left:
        ui.hero('CUSTOMER CARE • SECURE ACCESS', 'Support made simple.', 'Get help with your orders, track support requests and connect with our team. Sign in to your Riverside account to get started.')
        ui.login_features()
    with right:
        login_form()


def login_form():
    privacy_notice()
    if 'auth_notice' in st.session_state:
        st.success(st.session_state.pop('auth_notice'))
    page=st.session_state.get('auth_page','Login')
    a,b,c=st.columns(3)
    if a.button('Login',type='primary' if page=='Login' else 'secondary',use_container_width=True): navigate('Login')
    if b.button('Create account',type='primary' if page=='Create Account' else 'secondary',use_container_width=True): navigate('Create Account')
    if c.button('Reset password',type='primary' if page=='Forgot Password' else 'secondary',use_container_width=True): navigate('Forgot Password')
    st.subheader(page)
    if page=='Login':
        with st.form('login_form'):
            email=st.text_input('Email',max_chars=254)
            password=st.text_input('Password',type='password',max_chars=128)
            go=st.form_submit_button('Sign in',type='primary',use_container_width=True)
        if go:
            try:
                ok,msg,token=auth.login_user(email,password)
                if ok:
                    st.session_state.clear()
                    st.session_state['session_token']=token
                    st.rerun()
                else: st.error(msg)
            except Exception as e: report_error(e)
        if st.button('Forgot password? Reset password here'):
            navigate('Forgot Password')
    elif page=='Create Account':
        st.caption('Enter your email and password, then confirm ownership using the six-digit code sent to your inbox.')
        with st.form('signup_request'):
            email=st.text_input('Email',value=st.session_state.get('signup_email',''),max_chars=254)
            password=st.text_input('Password (15–128 characters)',type='password',max_chars=128)
            confirm=st.text_input('Confirm password',type='password',max_chars=128)
            consent=st.checkbox('I have read the privacy notice.')
            go=st.form_submit_button('Send verification code',type='primary',use_container_width=True)
        if go:
            try:
                if not consent: raise ValueError('Please read and acknowledge the privacy notice.')
                if password!=confirm: raise ValueError('Passwords do not match.')
                ok,msg=accounts.request_signup(email,password)
                if ok:
                    st.session_state['signup_email']=accounts.normalize(email)
                    st.success(msg)
                else: st.error(msg)
            except ValueError as e: st.error(str(e))
            except Exception as e: report_error(e)
        if st.button('Already registered? Log in here'): navigate('Login')
        if st.button('Forgot password? Click here to reset password'): navigate('Forgot Password')
        if st.session_state.get('signup_email'):
            st.write('Confirm verification for: '+st.session_state['signup_email'])
            with st.form('signup_confirm'):
                code=st.text_input('Six-digit verification code',max_chars=6)
                p=st.text_input('Retype your password',type='password',max_chars=128)
                c=st.text_input('Confirm password',type='password',max_chars=128)
                verify=st.form_submit_button('Verify and create account',type='primary',use_container_width=True)
            if verify:
                try:
                    if p!=c: raise ValueError('Passwords do not match.')
                    ok,msg=accounts.confirm_signup(st.session_state['signup_email'],code,p)
                    if ok:
                        st.session_state.pop('signup_email',None)
                        st.session_state['auth_notice']=msg
                        navigate('Login')
                    else: st.error(msg)
                except ValueError as e: st.error(str(e))
                except Exception as e: report_error(e)
    else:
        with st.form('forgot_form'):
            email=st.text_input('Registered email',max_chars=254)
            go=st.form_submit_button('Send reset link',type='primary',use_container_width=True)
        if go:
            try:
                ok,msg=auth.request_password_reset(email)
                (st.success if ok else st.error)(msg)
            except Exception as e: report_error(e)
        if st.button('Back to login'): navigate('Login')


def customer_portal(user,token):
    ui.hero('CUSTOMER PORTAL', 'How can we help?', 'Your AI support assistant is here to help with orders, questions and complaints. Track your requests in one place.')
    privacy_notice()
    chat,history,settings=st.tabs(['AI Support Chat','My Tickets','Account Settings'])
    with chat:
        st.caption('AI support • Simple questions are answered in chat. Important requests may be sent by email or reviewed by staff.')
        st.info('Keep your information safe: never share passwords, verification codes, identity numbers or payment card details in chat.')
        records=tickets.get_customer_tickets(token)
        if not records:
            ui.empty('Welcome to Riverside Support', 'Start a conversation or choose a common topic below.')
        elif len(records)>30:
            st.caption('Showing your latest 30 requests. Find older requests in My Tickets.')
        for r in reversed(records[:30]):
            with st.chat_message('user'):
                ui.plain(r['ticket_text'])
            with st.chat_message('assistant'):
                status=r['status']
                if r.get('final_reply') and status in ('completed','acknowledged','pending_approval','escalated'):
                    ui.plain(r['final_reply'])
                elif status=='pending_approval': st.write('Your request requires staff review.')
                elif status=='escalated': st.write('Your case has been escalated for further investigation.')
                elif status=='failed': st.write('Processing could not be confirmed. Please contact support before retrying.')
                else: st.write('Your request is being handled.')
                st.caption(f"Ticket #{r['ticket_id']}")
                ui.status_chip(status)
        # Suggested questions populate the form without automatically sending anything.
        if not records:
            st.caption('Try asking')
            prompts=('What can you help me with?', 'How can I check my order?', 'I have a delivery issue.')
            for col,prompt in zip(st.columns(3),prompts):
                col.button(prompt,use_container_width=True,on_click=lambda value=prompt: st.session_state.update(customer_message_input=value))
        # A form inside the chat tab works across Streamlit versions.
        with st.form('customer_message',clear_on_submit=True):
            text=st.text_area('Your message',placeholder='Describe your question or issue. Include your order reference if relevant.',max_chars=5000,height=110,key='customer_message_input')
            go=st.form_submit_button('Send message',type='primary',use_container_width=True)
        if go:
            try:
                with st.spinner('Support agent is processing your request…'):
                    workflow.submit_and_process(token,text)
                st.rerun()
            except (ValueError,PermissionError) as e: st.error(str(e))
            except Exception as e: report_error(e)
    with history:
        ui.section('My support tickets','REQUEST HISTORY')
        records=tickets.get_customer_tickets(token)
        a,b,c=st.columns(3)
        a.metric('All requests',len(records))
        b.metric('Completed',sum(r['status']=='completed' for r in records))
        c.metric('Open / needs attention',sum(r['status']!='completed' for r in records))
        search=st.text_input('Search tickets',placeholder='Ticket number or message',key='history_search').strip().casefold()
        status_filter=st.selectbox('Status',['All statuses']+list(ui.STATUS),format_func=lambda x: 'All statuses' if x=='All statuses' else ui.status_label(x),key='history_status')
        filtered=[r for r in records if (status_filter=='All statuses' or r['status']==status_filter) and (not search or search in str(r['ticket_id']) or search in (r.get('ticket_text') or '').casefold())]
        for r in filtered:
            with st.expander(f"Ticket #{r['ticket_id']} · {ui.status_label(r['status'])}"):
                ui.status_chip(r['status'])
                ui.plain(r['ticket_text'])
                if r.get('final_reply') and r['status'] in ('completed','acknowledged','pending_approval','escalated'):
                    ui.plain(r['final_reply'])
                st.caption(str(r['created_at']))
        if not filtered: ui.empty('No matching tickets','New requests will appear here. Try another search or status filter.')
    with settings:
        ui.section('Account settings','YOUR PROFILE')
        st.caption('SIGNED IN AS')
        ui.plain(user['email'])
        st.caption('Customer account · Password recovery is available from the shared sign-in screen.')
        st.divider()
        st.subheader('Delete account')
        st.warning('This permanently removes your login, support tickets and associated workflow checkpoints from this application. Separate order records and previously sent emails are not automatically removed.')
        with st.form('delete_account'):
            password=st.text_input('Retype your current password',type='password',max_chars=128)
            confirmed=st.checkbox('I understand and want to permanently delete my account.')
            go=st.form_submit_button('Delete my account')
        if go:
            if not confirmed: st.error('Please confirm account deletion.')
            else:
                try:
                    ok,msg=accounts.delete_account(token,password)
                    if ok:
                        st.session_state.clear()
                        st.query_params.clear()
                        st.session_state['auth_notice']=msg
                        st.rerun()
                    else: st.error(msg)
                except Exception as e: report_error(e)


def staff_portal(user,token):
    auth.require_staff(token)
    ui.hero('STAFF WORKSPACE','Support operations', 'Monitor service activity, review AI-generated responses and manage cases that need human attention.')
    if 'review_message' in st.session_state: st.success(st.session_state.pop('review_message'))
    dash,pending,work=st.tabs(['Dashboard','Pending Approvals','Agent Work'])
    with dash:
        s=tickets.get_dashboard_stats(token)
        ui.section('Service overview','LIVE DATABASE METRICS')
        for col,label,key in zip(st.columns(4),('Completed Past Week','Completed Yesterday','Completed Today','Pending Today'),('completed_week','completed_yesterday','completed_today','pending_today')):
            col.metric(label,s[key])
        st.divider()
        ui.section('Work queue','ALL DATES')
        a,b=st.columns(2)
        a.metric('Total Tickets',s['total_tickets'])
        b.metric('Total Pending Approvals',s['pending_approval_total'])
        st.caption('Malaysia time · past week includes today and previous six days · pending today counts unresolved tickets created today.')
        if s['total_tickets']:
            st.markdown('**Share of all tickets awaiting approval**')
            st.progress(min(1.0,s['pending_approval_total']/s['total_tickets']))
            st.caption(f"{s['pending_approval_total']} of {s['total_tickets']} tickets are waiting for a staff decision.")
    with pending:
        rows=tickets.get_pending_tickets(token)
        ui.section('Review queue','HUMAN IN THE LOOP')
        st.caption(f'{len(rows)} case(s) awaiting a staff decision. Review the original complaint, risk flags and draft before sending.')
        q=st.text_input('Search approval queue',placeholder='Ticket number, category or complaint',key='approval_search').strip().casefold()
        urgency=st.selectbox('Urgency',['All urgencies']+sorted({str(r.get('urgency') or 'unknown') for r in rows}),key='approval_urgency')
        filtered=[r for r in rows if (urgency=='All urgencies' or str(r.get('urgency') or 'unknown')==urgency) and (not q or q in ' '.join(str(r.get(k) or '') for k in ('ticket_id','category','ticket_text')).casefold())]
        if not filtered: ui.empty('No matching approvals','New cases requiring human review will appear here.')
        for r in filtered:
            tid=r['ticket_id']
            with st.expander(f"Ticket #{tid} — {r.get('category') or 'General'} · {r.get('urgency') or 'unknown'}"):
                ui.status_chip('pending_approval')
                a,b,c=st.columns(3)
                a.caption('CATEGORY')
                a.write(str(r.get('category') or 'General').title())
                b.caption('URGENCY')
                b.write(str(r.get('urgency') or 'Unknown').title())
                c.caption('SENTIMENT')
                c.write(str(r.get('sentiment') or 'Unknown').title())
                st.caption('CUSTOMER')
                ui.plain(r['customer_email'])
                st.markdown('**Original request**')
                ui.plain(r['ticket_text'])
                st.markdown('**Risk assessment**')
                for reason in r.get('risk_reasons') or []: st.warning(str(reason))
                st.markdown('**Review and decide**')
                st.caption('Approve original sends the original draft; Edit & Send uses your changes. Reject & Escalate requires a note. Keep unresolved complaints open.')
                with st.form(f'review_{tid}'):
                    draft=st.text_area('AI draft / editable reply',value=r.get('draft_reply') or '',height=230,max_chars=10000)
                    note=st.text_area('Staff review notes',max_chars=2000)
                    keep_open=st.checkbox('Keep case open after sending (acknowledgment or investigation)',value=True)
                    confirmed=st.checkbox('I reviewed the policy, order ownership and reply. No unsupported refund or legal decision is promised.')
                    a,b,c=st.columns(3)
                    approve=a.form_submit_button('Approve original',type='primary',use_container_width=True)
                    edit=b.form_submit_button('Edit & Send',use_container_width=True)
                    reject=c.form_submit_button('Reject & Escalate',use_container_width=True)
                action='approve' if approve else 'edit' if edit else 'reject' if reject else None
                if action:
                    if action!='reject' and not confirmed: st.error('Confirm the policy and reply review before sending.')
                    else:
                        try:
                            with st.spinner('Resuming workflow…'):
                                result=workflow.review_ticket(token,tid,action,draft,note,keep_open)
                            st.session_state['review_message']=f"Ticket #{tid}: {result['status']}"
                            st.rerun()
                        except (ValueError,PermissionError) as e: st.error(str(e))
                        except Exception as e: report_error(e)
    with work:
        ui.section('Open cases and exceptions','AGENT WORK')
        st.caption('Acknowledged and escalated cases remain open. Failed cases require manual investigation; do not blindly resend an email.')
        rows=workflow.get_open_tickets(token)
        if rows:
            status_filter=st.selectbox('Filter cases',['All statuses']+sorted({r['status'] for r in rows}),format_func=lambda x: 'All statuses' if x=='All statuses' else ui.status_label(x),key='work_status')
            visible=[dict(r,status=ui.status_label(r['status'])) for r in rows if status_filter=='All statuses' or r['status']==status_filter]
            st.dataframe(visible,hide_index=True,use_container_width=True)
        else: ui.empty('No open cases','Cases awaiting investigation or manual recovery appear here.')


# Reset and legacy verification routes are kept compatible with existing links.
if st.query_params.get('reset_token'):
    recovery_page(st.query_params['reset_token'])
    st.stop()
if st.query_params.get('verify_token'):
    recovery_page(st.query_params['verify_token'],legacy=True)
    st.stop()
token=st.session_state.get('session_token')
user=auth.validate_session(token) if token else None
if not user:
    st.session_state.pop('session_token',None)
    login_page()
    st.stop()
with st.sidebar:
    ui.brand()
    st.divider()
    st.caption('SIGNED-IN ACCOUNT')
    ui.plain(user['email'])
    st.caption('Staff workspace' if user['role']=='emp' else 'Customer workspace')
    st.divider()
    st.caption('Secure session • Riverside Support')
if st.sidebar.button('Sign out',use_container_width=True):
    try: logout()
    except Exception as e: report_error(e); st.stop()
if user['role']=='customer': customer_portal(user,token)
elif user['role']=='emp': staff_portal(user,token)
else: st.error('Unauthorized account role.'); st.stop()

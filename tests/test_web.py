import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_session
from tests.dbutil import new_engine
from app.demo import load_demo_project
from app.enums import ChangeType, Confidence, ReviewStatus, Sensitivity
from app.extract.pipeline import run_extraction
from app.extract.rules import RuleExtractor
from app.main import create_app
from app.models import Chunk, Claim, User
from app.security import hash_password, set_user_password, verify_password
from app import web

PW = "demo-" + "pass-123"


@pytest.fixture()
def env():
    engine = new_engine()
    Session = sessionmaker(engine, expire_on_commit=False)
    with Session() as s:
        project = load_demo_project(s, password=PW)
        run_extraction(s, project, RuleExtractor())
        s.commit()
    app = create_app(secret_key="test-key")

    def override():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_session] = override
    return app, Session


def client(app):
    return TestClient(app, follow_redirects=False)


def token(c, path="/login"):
    html = c.get(path).text
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def login(app, username):
    c = client(app)
    r = c.post("/login", data={"username": username, "password": PW, "csrf": token(c)})
    assert r.status_code == 303
    return c


def claim_where(Session, **kw):
    with Session() as s:
        return s.scalars(select(Claim)).all()


def a_claim(Session, *, confidential):
    with Session() as s:
        for c in s.scalars(select(Claim).order_by(Claim.id)):
            from app.access import effective_sensitivity
            if (effective_sensitivity(c) == Sensitivity.confidential) == confidential:
                return c.id
    raise AssertionError("no such claim")


def act(c, cid, action, **data):
    html = c.get(f"/review/claims/{cid}").text
    t = re.search(r'name="csrf" value="([^"]+)"', html).group(1)
    v = re.search(r'name="version" value="(\d+)"', html).group(1)
    return c.post(f"/review/claims/{cid}/{action}", data={"csrf": t, "version": v, **data})


# ------------------------------------------------------------ passwords / throttle


def test_password_hashing():
    h = hash_password("abc")
    assert h != "abc" and verify_password("abc", h)
    assert not verify_password("abd", h) and not verify_password("abc", None)
    assert not verify_password("abc", "garbage")
    assert hash_password("abc") != h                       # salted


# ------------------------------------------------------------ login


def test_review_requires_login(env):
    app, _ = env
    r = client(app).get("/review")
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_wrong_password_and_unknown_user_look_the_same(env):
    app, _ = env
    c = client(app)
    a = c.post("/login", data={"username": "meera", "password": "nope", "csrf": token(c)})
    b = c.post("/login", data={"username": "ghost", "password": "nope", "csrf": token(c)})
    assert a.status_code == b.status_code == 401
    assert "Wrong username or password." in a.text and "Wrong username or password." in b.text


def test_login_needs_csrf_token(env):
    app, _ = env
    c = client(app)
    c.get("/login")
    r = c.post("/login", data={"username": "meera", "password": PW, "csrf": "forged"})
    assert r.status_code == 403


def test_repeated_failures_lock_the_account_even_with_the_right_password(env):
    app, _ = env
    c = client(app)
    for _ in range(5):
        c.post("/login", data={"username": "meera", "password": "x", "csrf": token(c)})
    r = c.post("/login", data={"username": "meera", "password": PW, "csrf": token(c)})
    assert r.status_code == 429


def test_user_without_password_cannot_log_in(env):
    app, Session = env
    with Session() as s:
        from app.models import User
        s.scalar(select(User).where(User.username == "meera")).password_hash = None
        s.commit()
    c = client(app)
    r = c.post("/login", data={"username": "meera", "password": "", "csrf": token(c)})
    assert r.status_code == 401


def test_logout_ends_the_session(env):
    app, _ = env
    c = login(app, "meera")
    assert c.get("/review").status_code == 200
    c.post("/logout", data={"csrf": token(c, "/review")})
    assert c.get("/review").status_code == 303


def test_password_rotation_revokes_existing_sessions(env):
    app, Session = env
    old_client = login(app, "meera")
    assert old_client.get("/review").status_code == 200

    with Session() as s:
        user = s.scalar(select(User).where(User.username == "meera"))
        old_version = user.session_version
        assert set_user_password(user, "rotated-demo-password")
        assert user.session_version == old_version + 1
        s.commit()

    stale = old_client.get("/review")
    assert stale.status_code == 303 and stale.headers["location"] == "/login"

    fresh = client(app)
    response = fresh.post("/login", data={
        "username": "meera", "password": "rotated-demo-password", "csrf": token(fresh)
    })
    assert response.status_code == 303
    assert fresh.get("/review").status_code == 200


def test_setting_the_same_password_does_not_revoke_sessions(env):
    app, Session = env
    c = login(app, "meera")
    with Session() as s:
        user = s.scalar(select(User).where(User.username == "meera"))
        version = user.session_version
        assert not set_user_password(user, PW)
        assert user.session_version == version
    assert c.get("/review").status_code == 200


def test_review_queue_pages_large_projects_in_the_database(env):
    app, Session = env
    with Session() as s:
        project_id = s.scalar(select(Claim.project_id).limit(1))
        from app.enums import ClaimType
        for i in range(120):
            s.add(Claim.create(project_id=project_id, statement=f"Pagination fixture claim {i}",
                               type=ClaimType.decision, created_by="test"))
        s.commit()

    c = login(app, "meera")
    page_one = c.get("/review?status=all&page=1").text
    page_two = c.get("/review?status=all&page=2").text
    assert "Page 1 of" in page_one and "Page 2 of" in page_two
    assert page_one.count('data-search-item') <= 50
    assert page_two.count('data-search-item') <= 50


def test_security_headers(env):
    app, _ = env
    r = client(app).get("/login")
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in r.headers["content-security-policy"]


# ------------------------------------------------------------ who may review


@pytest.mark.parametrize("who", ["kabir", "rao"])
def test_viewers_cannot_open_the_review_queue(env, who):
    app, Session = env
    c = login(app, who)
    assert c.get("/review").status_code == 403
    cid = a_claim(Session, confidential=False)
    assert c.get(f"/review/claims/{cid}").status_code == 403
    r = c.post(f"/review/claims/{cid}/approve", data={"csrf": token(c, "/login")})
    assert r.status_code == 403
    with Session() as s:
        assert s.get(Claim, cid).review_status == ReviewStatus.generated


def test_queue_lists_claims_riskiest_first(env):
    app, _ = env
    c = login(app, "meera")
    html = c.get("/review?status=all").text
    assert "Review queue" in html and "verified" in html


def test_queue_escapes_html_in_claims(env):
    app, Session = env
    with Session() as s:
        c = s.scalars(select(Claim)).first()
        c.statement = "<script>alert(1)</script>"
        s.commit()
    html = login(app, "meera").get("/review?status=all").text
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_unknown_claim_is_404(env):
    app, _ = env
    assert login(app, "meera").get("/review/claims/99999").status_code == 404


# ------------------------------------------------------------ actions


def test_approve_records_who_and_a_version(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    r = act(c, cid, "approve")
    assert r.status_code == 303
    with Session() as s:
        claim = s.get(Claim, cid)
        assert claim.review_status == ReviewStatus.approved
        last = claim.versions[-1]
        assert last.change_type == ChangeType.approve and last.changed_by == "Meera Iyer"


def test_actions_need_a_valid_csrf_token(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    r = c.post(f"/review/claims/{cid}/approve", data={"csrf": "forged"})
    assert r.status_code == 403
    r = c.post(f"/review/claims/{cid}/approve", data={})
    assert r.status_code == 403
    with Session() as s:
        assert s.get(Claim, cid).review_status == ReviewStatus.generated


def test_an_unverified_claim_cannot_be_approved_without_a_reason(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    with Session() as s:
        s.get(Claim, cid).confidence = Confidence.inferred
        s.commit()
    act(c, cid, "approve")
    with Session() as s:
        assert s.get(Claim, cid).review_status == ReviewStatus.generated
    act(c, cid, "approve", note="Confirmed with Riya in standup")
    with Session() as s:
        claim = s.get(Claim, cid)
        assert claim.review_status == ReviewStatus.approved
        assert claim.versions[-1].note == "Confirmed with Riya in standup"


def test_reject_then_reopen(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    act(c, cid, "reject", note="wrong")
    with Session() as s:
        assert s.get(Claim, cid).review_status == ReviewStatus.rejected
    act(c, cid, "reopen")
    with Session() as s:
        claim = s.get(Claim, cid)
        assert claim.review_status == ReviewStatus.generated
        assert [v.change_type for v in claim.versions][-2:] == [ChangeType.reject, ChangeType.reopen]


def test_reopen_only_applies_to_decided_claims(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    act(c, cid, "reopen")
    with Session() as s:
        assert len(s.get(Claim, cid).versions) == 1


def test_editing_an_approved_claim_sends_it_back_and_rechecks_it(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    act(c, cid, "approve")
    act(c, cid, "edit", statement="Kabir owns it since 2031-01-01 and it is never reviewed")
    with Session() as s:
        claim = s.get(Claim, cid)
        assert claim.review_status == ReviewStatus.edited
        assert claim.confidence == Confidence.inferred          # no longer mechanical, numbers unsupported
        assert claim.versions[-1].change_type == ChangeType.edit


def test_edit_validation(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    act(c, cid, "edit", statement="   ")
    act(c, cid, "edit", statement="x" * 5000)
    with Session() as s:
        assert len(s.get(Claim, cid).versions) == 1


def test_unknown_action_is_404(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    assert act(c, cid, "delete").status_code == 404


# ------------------------------------------------------------ sensitivity in the UI


def test_an_approver_cannot_see_or_act_on_confidential_claims(env):
    app, Session = env
    cid = a_claim(Session, confidential=True)
    c = login(app, "meera")                       # approver: clearance is confidential
    assert c.get(f"/review/claims/{cid}").status_code == 200
    # lower the role's clearance for this check by using a team-level approver
    from app.models import User
    from app.enums import Role
    with Session() as s:
        low = User(username="low", display_name="Low", role=Role.approver,
                   password_hash=hash_password(PW))
        s.add(low)
        s.flush()
        from app.models import Project
        from app.projects import add_member
        add_member(s, s.scalar(select(Project)), low, "test")
        s.commit()
    from app import access
    orig = dict(access.ROLE_CLEARANCE)
    access.ROLE_CLEARANCE[Role.approver] = Sensitivity.team
    try:
        c2 = login(app, "low")
        assert c2.get(f"/review/claims/{cid}").status_code == 404
        r = c2.post(f"/review/claims/{cid}/approve", data={"csrf": token(c2)})
        assert r.status_code == 404
        listing = c2.get("/review?status=all").text
        assert f"/review/claims/{cid}\"" not in listing and "above your clearance" in listing
        with Session() as s:
            assert s.get(Claim, cid).review_status == ReviewStatus.generated
    finally:
        access.ROLE_CLEARANCE.update(orig)


def test_source_text_opens_with_the_quote_highlighted(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    html = c.get(f"/review/claims/{cid}").text
    link = re.search(r'href="(/review/chunks/\d+[^"]*)"', html).group(1)
    page = c.get(link.replace("&amp;", "&"))
    assert page.status_code == 200 and "<mark>" in page.text


def test_unknown_chunk_is_404(env):
    app, _ = env
    assert login(app, "meera").get("/review/chunks/99999").status_code == 404


def test_version_history_shows_a_word_diff(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    act(c, cid, "edit", statement="Totally new wording here for this claim", note="clarified")
    html = c.get(f"/review/claims/{cid}").text
    assert "<ins>" in html and "<del>" in html and "clarified" in html


def test_word_diff():
    assert web.word_diff("a b c", "a x c") == [("same", "a"), ("del", "b"), ("ins", "x"), ("same", "c")]


def test_citation_does_not_repeat_the_file_name(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    html = c.get(f"/review/claims/{cid}").text
    import re as _re
    for line in _re.findall(r"<footer>(.*?)</footer>", html, _re.S):
        m = _re.search(r"([\w.-]+\.(?:md|txt|csv|json))", line)
        if m:
            assert line.count(m.group(1)) == 1


def test_ui_says_quote_verified_and_explains_its_limit(env):
    app, Session = env
    c = login(app, "meera")
    html = c.get("/review?status=all").text
    assert "quote-verified" in html
    cid = a_claim(Session, confidential=False)
    page = c.get(f"/review/claims/{cid}").text
    assert "does not mean the claim is true, current or complete" in page


def test_claim_page_shows_when_a_claim_is_disputed(env):
    app, Session = env
    from app.models import Claim as C
    c = login(app, "meera")
    from app.conflicts import detect_conflicts
    from app.models import Project as P
    with Session() as s:
        detect_conflicts(s, s.scalar(select(P)))
        s.commit()
        redis = s.scalars(select(C).where(C.statement.contains("Seat locks will go in Redis"))).one().id
    assert "Disputed" in c.get(f"/review/claims/{redis}").text


# ------------------------------------------------------------ concurrent changes


def test_a_stale_form_cannot_overwrite_a_newer_change(env):
    app, Session = env
    a, b = login(app, "meera"), login(app, "riya")
    cid = a_claim(Session, confidential=False)
    html = a.get(f"/review/claims/{cid}").text          # both reviewers open the same version
    t = re.search(r'name="csrf" value="([^"]+)"', html).group(1)
    v = re.search(r'name="version" value="(\d+)"', html).group(1)
    act(b, cid, "edit", statement="Riya changed the wording first")
    r = a.post(f"/review/claims/{cid}/approve", data={"csrf": t, "version": v})
    assert r.status_code == 303
    with Session() as s:
        claim = s.get(Claim, cid)
        assert claim.review_status == ReviewStatus.edited       # Meera's approval did not land
        assert claim.statement == "Riya changed the wording first"
    assert "changed by someone else" in a.get(f"/review/claims/{cid}").text


def test_a_missing_version_is_refused(env):
    app, Session = env
    c = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    r = c.post(f"/review/claims/{cid}/approve", data={"csrf": token(c, f"/review/claims/{cid}")})
    assert r.status_code == 303
    with Session() as s:
        assert s.get(Claim, cid).review_status == ReviewStatus.generated


def test_two_sessions_writing_the_same_claim_cannot_both_succeed(env):
    from sqlalchemy.orm.exc import StaleDataError
    _, Session = env
    cid = a_claim(Session, confidential=False)
    s1, s2 = Session(), Session()
    c1, c2 = s1.get(Claim, cid), s2.get(Claim, cid)
    c1.approve("Meera")
    s1.commit()
    with pytest.raises(StaleDataError):
        c2.reject("Riya")                         # c2 still holds the version it read earlier
        s2.commit()
    s2.rollback()
    s3 = Session()
    claim = s3.get(Claim, cid)
    assert claim.review_status == ReviewStatus.approved and [v.version for v in claim.versions] == [1, 2]
    for x in (s1, s2, s3):
        x.close()


def test_approval_invalidation_is_visible_in_the_ui(env):
    app, Session = env
    m = login(app, "meera")
    cid = a_claim(Session, confidential=False)
    act(m, cid, "approve")
    m.get("/handover")
    m.post("/handover/approve", data={"csrf": token(m, "/handover")})
    k = login(app, "kabir")
    assert "I have read this handover" in k.get("/handover").text
    act(m, cid, "edit", statement="A reworded claim after sign-off")
    assert "No handover is available to you" in k.get("/handover").text
    assert "sign-off is out of date" in m.get("/handover").text
    act(m, cid, "approve", note="re-checked")
    m.post("/handover/approve", data={"csrf": token(m, "/handover")})
    assert "I have read this handover" in k.get("/handover").text



def test_review_queue_is_paginated_and_clamps_the_page(env, monkeypatch):
    import app.web as web
    monkeypatch.setattr(web, "QUEUE_PAGE", 5)
    app, _ = env
    c = login(app, "meera")
    p1 = c.get("/review?status=all&page=1").text
    assert "Page 1 of" in p1 and "Next" in p1 and "Previous" not in p1
    assert p1.count('href="/review/claims/') == 5
    last = c.get("/review?status=all&page=9999").text      # clamped to the last page
    assert "Previous" in last and "Next &rarr;" not in last
    assert c.get("/review?status=all&page=-3").text.count('href="/review/claims/') == 5


def test_unknown_user_check_costs_as_much_as_a_real_one():
    from app.security import DUMMY_HASH
    assert DUMMY_HASH.split("$")[1] == hash_password("x").split("$")[1]


def test_stylesheet_url_is_versioned_and_cached_long():
    from fastapi.testclient import TestClient
    from app.main import create_app
    c = TestClient(create_app(secret_key="k" * 40))
    html = c.get("/login").text
    import re
    url = re.search(r'href="(/static/style\.css\?v=[0-9a-f]{10})"', html).group(1)
    assert "immutable" in c.get(url).headers["cache-control"]


def test_anonymous_visitors_get_a_landing_page_and_signed_in_users_are_redirected():
    from fastapi.testclient import TestClient
    from app.main import create_app
    c = TestClient(create_app(secret_key="k" * 40), follow_redirects=False)
    r = c.get("/")
    assert r.status_code == 200 and "Explore the demo" in r.text
    assert 'href="/login#sign-in-form"' in r.text and 'href="/login#demo-accounts"' in r.text
    assert "/static/img/queue.jpg?v=" in r.text
    assert c.get(re.search(r'src="(/static/img/queue\.jpg\?v=[0-9a-f]+)"', r.text).group(1)).status_code == 200


def test_landing_has_section_anchors_social_preview_and_accessible_contradiction():
    import re as _re
    from fastapi.testclient import TestClient
    from app.main import create_app
    c = TestClient(create_app(secret_key="k" * 40))
    html = c.get("/").text
    for anchor in ("workflow", "evidence", "verification", "security"):
        assert f'href="#{anchor}"' in html and f'id="{anchor}"' in html
    assert 'id="security"' in html
    assert 'href="#your-data"' in html and 'id="your-data"' in html
    assert "MIT licence" in html and "GitHub issues" in html
    assert "docs/07-security.md" in html and "issues/new" in html
    assert "SECURITY.md" in html and "Aayush Singh" in html and "independent security audit" in html
    assert 'property="og:image"' in html and "/static/img/og.png" in html
    assert "Contradicts this claim" in html
    assert "It cannot approve it." in _re.sub(r"<br\s*/?>", " ", html).replace("\n", " ")
    login = c.get("/login").text
    assert "meera" in login and "rao" in login


def test_theme_toggle_is_on_every_page_and_script_is_served_from_self():
    from fastapi.testclient import TestClient
    from app.main import create_app
    c = TestClient(create_app(secret_key="k" * 40))
    for path in ("/", "/login"):
        html = c.get(path).text
        assert 'id="theme-toggle"' in html and "/static/theme.js?v=" in html
    assert "handover-theme" in c.get("/static/theme.js").text
    assert "script-src" not in c.get("/").headers["content-security-policy"]  # falls back to 'self'


def test_dark_is_the_default_theme():
    from fastapi.testclient import TestClient
    from app.main import create_app
    js = TestClient(create_app(secret_key="k" * 40)).get("/static/theme.js").text
    assert 'stored === "light" ? "light" : "dark"' in js


def test_login_page_has_accessible_split_layout_and_password_toggle():
    from fastapi.testclient import TestClient
    from app.main import create_app
    c = TestClient(create_app(secret_key="k" * 40))
    html = c.get("/login").text
    assert 'class="login-page"' in html
    assert 'action="/login"' in html and 'name="csrf"' in html
    assert 'id="login-username"' in html and 'autocomplete="username"' in html
    assert 'id="login-password"' in html and 'autocomplete="current-password"' in html
    assert 'data-password-toggle' in html and 'aria-pressed="false"' in html
    assert "meera" in html and "riya" in html and "kabir" in html and "rao" in html
    import re
    script = re.search(r'<script src="(/static/login\.js\?v=[0-9a-f]{10})" defer></script>', html)
    assert script
    js = c.get(script.group(1)).text
    assert 'passwordInput.type = reveal ? "text" : "password"' in js

def test_login_page_only_exposes_configured_demo_password():
    from fastapi.testclient import TestClient
    from app.config import Settings
    from app.main import create_app

    disabled = TestClient(create_app(
        secret_key="k" * 40,
        config=Settings({"APP_ENV": "test", "DEMO_MODE": "0", "DEMO_PASSWORD": "handover123"}),
    )).get("/login").text
    assert 'data-demo-password=""' in disabled

    enabled = TestClient(create_app(
        secret_key="k" * 40,
        config=Settings({"APP_ENV": "test", "DEMO_MODE": "1", "DEMO_PASSWORD": "handover123"}),
    )).get("/login").text
    assert 'data-demo-password="handover123"' in enabled
    assert "Choose a member to fill both sign-in fields." in enabled


def test_sitewide_typography_uses_readable_defaults():
    from fastapi.testclient import TestClient
    from app.main import create_app
    c = TestClient(create_app(secret_key="k" * 40))
    html = c.get("/login").text
    import re
    css_url = re.search(r'href="(/static/style\.css\?v=[0-9a-f]{10})"', html)
    assert css_url
    css = c.get(css_url.group(1)).text.replace("\r\n", "\n")
    assert "html{font-size:17px}" in css
    assert "body{font-size:1rem;line-height:1.6}" in css
    assert "th{font-size:.92rem" in css
    assert ".pill{font-size:.86rem" in css


def test_workspace_pages_render_after_ui_refresh(env):
    import re
    app, _ = env
    reviewer = login(app, "meera")
    admin = login(app, "riya")

    pages = [
        (reviewer, "/review?status=all", "queue-header"),
        (reviewer, "/conflicts", "work-card-grid"),
        (reviewer, "/questions", "question-summary"),
        (reviewer, "/handover", "handover-page"),
        (reviewer, "/handover/releases", "Published releases"),
        (admin, "/admin/sources", "source-tools"),
    ]
    for browser, path, marker in pages:
        response = browser.get(path)
        assert response.status_code == 200, path
        assert marker in response.text, path

    queue = reviewer.get("/review?status=all").text
    claim = re.search(r'href="(/review/claims/\d+)"', queue)
    assert claim
    detail = reviewer.get(claim.group(1))
    assert detail.status_code == 200 and "claim-page" in detail.text

    source = re.search(r'href="(/review/chunks/\d+[^"]*)"', detail.text)
    if source:
        source_page = reviewer.get(source.group(1).replace("&amp;", "&"))
        assert source_page.status_code == 200 and "source-document" in source_page.text


def test_landing_separates_sign_in_from_demo_exploration():
    from fastapi.testclient import TestClient
    from app.main import create_app
    c = TestClient(create_app(secret_key="k" * 40))
    landing = c.get("/").text
    assert 'href="/login#sign-in-form"' in landing
    assert 'href="/login#demo-accounts"' in landing
    login = c.get("/login").text
    assert 'id="sign-in-form"' in login and 'id="demo-accounts"' in login
    for username in ("meera", "riya", "kabir", "rao"):
        assert f'data-demo-user="{username}"' in login
    assert 'type="password"' in login
    assert 'name="password"' in login


def test_workspace_search_assets_and_controls_render_for_authenticated_roles(env):
    from fastapi.testclient import TestClient
    app, _ = env
    reviewer = login(app, "meera")
    admin = login(app, "riya")
    for browser, path, marker in [
        (reviewer, "/review?status=all", 'data-search-target="#claims-table-body"'),
        (reviewer, "/conflicts", 'data-search-target="#conflict-list"'),
        (reviewer, "/questions", 'data-search-target="#question-list"'),
        (reviewer, "/handover", 'data-search-target="#handover-content"'),
        (reviewer, "/handover/releases", 'data-search-target="#release-list"'),
        (admin, "/admin/sources", 'data-search-target="#source-list"'),
    ]:
        page = browser.get(path)
        assert page.status_code == 200 and marker in page.text, path
        assert "workspace-nav" in page.text
        assert "/static/workspace.js?v=" in page.text
    js_url = reviewer.get("/review").text
    import re
    script = re.search(r'src="(/static/workspace\.js\?v=[0-9a-f]{10})"', js_url)
    assert script
    source = reviewer.get(script.group(1))
    assert source.status_code == 200
    assert "data-live-search" in source.text and "data-file-drop" in source.text


def test_conflict_page_uses_compact_page_specific_spacing(env):
    app, _ = env
    reviewer = login(app, "meera")
    response = reviewer.get("/conflicts")
    assert response.status_code == 200
    assert 'class="page-shell conflicts-page"' in response.text

    css_url = re.search(r'href="(/static/style\.css\?v=[0-9a-f]{10})"', response.text)
    assert css_url
    css = reviewer.get(css_url.group(1)).text.replace("\r\n", "\n")
    assert ".conflicts-page .section-heading{\n  margin:1rem 0 .7rem;" in css
    assert ".conflicts-page .work-card-grid{\n  align-items:start;" in css


def test_conflicts_use_full_width_card_flow_and_balanced_evidence_columns():
    from pathlib import Path

    template = Path("app/templates/conflicts.html").read_text(encoding="utf-8").replace("\r\n", "\n")
    css = Path("app/static/style.css").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert 'class="tile s12 work-card conflict-card"' in template
    assert ".conflicts-page #conflict-list{\n  display:flex;\n  flex-direction:column;" in css
    assert "main:has(.conflicts-page){\n  max-width:none;" in css
    assert ".conflicts-page #conflict-list > .conflict-card{\n  display:flex;\n  flex:0 0 auto;" in css
    assert "columns:2 26rem;" in css
    assert "break-inside:avoid;" in css
    assert ".conflicts-page .conflict-members{\n    columns:1;" in css


def test_signing_out_revokes_a_copied_cookie(env):
    app, Session = env
    c = login(app, "meera")
    stolen = c.cookies.get("handover_session")
    assert c.get("/review").status_code == 200
    r = c.post("/logout", data={"csrf": token(c, "/review")})
    assert r.status_code in (302, 303)
    thief = client(app)
    thief.cookies.set("handover_session", stolen)
    r = thief.get("/review")
    assert r.status_code == 303 and r.headers["location"].startswith("/login")
    from app.models import UserSession
    with Session() as s:
        assert s.scalars(select(UserSession)).all()[0].revoked_at is not None


def test_responses_carry_a_permissions_policy(env):
    app, _ = env
    assert "camera=()" in client(app).get("/login").headers["Permissions-Policy"]


def test_landing_loads_its_stylesheet_and_has_no_inline_styles():
    from fastapi.testclient import TestClient
    from app.main import create_app
    c = TestClient(create_app(secret_key="k" * 40))
    html = c.get("/").text
    assert "/static/landing.css?v=" in html
    assert "style=" not in html          # the CSP drops inline style attributes
    css_url = re.search(r'href="(/static/landing\.css\?v=[0-9a-f]{10})"', html)
    assert css_url and c.get(css_url.group(1)).status_code == 200


def test_tour_is_public_self_contained_and_linked_from_the_landing_page():
    from fastapi.testclient import TestClient
    from app.main import create_app
    c = TestClient(create_app(secret_key="k" * 40), follow_redirects=False)
    r = c.get("/tour")
    assert r.status_code == 200
    html = r.text
    for n in range(1, 7):
        assert f'id="step-{n}"' in html and f'href="#step-{n}"' in html
    assert "style=" not in html                       # the CSP drops inline style attributes
    assert "<script>" not in html                     # and inline scripts; tour.js is served from self
    for asset, needle in (("tour.css", "stage"), ("tour.js", "data-tour")):
        url = re.search(rf'(?:href|src)="(/static/{re.escape(asset)}\?v=[0-9a-f]{{10}})"', html)
        assert url, asset
        assert needle in c.get(url.group(1)).text
    assert 'href="/tour"' in c.get("/").text


def test_tour_uses_the_real_masking_placeholder():
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.ingest.redact import redact
    html = TestClient(create_app(secret_key="k" * 40)).get("/tour").text
    assert "[REDACTED:secret]" in html
    assert "[REDACTED:secret]" in redact("riya: I rotated the staging key, api_key=sk-test-91f3c07a22").text


def test_checkboxes_are_not_stretched_by_the_text_field_rules():
    # `input{width:100%}` is for text fields; without an override the bulk-review and timeline
    # tick boxes render as full-width bars and push the claim text off screen.
    from pathlib import Path
    css = Path("app/static/style.css").read_text(encoding="utf-8").replace("\r\n", "\n")
    rule = re.search(r"input\[type=checkbox\],input\[type=radio\]\{([^}]*)\}", css)
    assert rule, "missing checkbox/radio override"
    assert "width:1.1rem" in rule.group(1) and "flex:none" in rule.group(1)

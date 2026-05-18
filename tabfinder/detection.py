from .models import BrowserTab

LOGIN_TITLE_KEYWORDS = [
    "登录", "登入", "sign in", "signin", "log in", "login",
    "注册", "register", "sign up", "signup",
    "验证码", "verify your", "authenticate",
    "forgot password", "忘记密码", "重置密码", "reset password",
]

LOGIN_URL_PATTERNS = [
    "/login", "/signin", "/sign-in", "/sign_in",
    "/auth/", "/oauth", "/sso/", "/cas/",
    "/register", "/signup", "/sign-up", "/sign_up",
    "/account/login", "/user/login", "/session/new",
    "/passport/", "/accounts/login",
]


def is_login_page(tab: BrowserTab) -> bool:
    title_l = tab.title.lower()
    url_l = tab.url.lower()
    for kw in LOGIN_TITLE_KEYWORDS:
        if kw in title_l:
            return True
    for pat in LOGIN_URL_PATTERNS:
        if pat in url_l:
            return True
    return False

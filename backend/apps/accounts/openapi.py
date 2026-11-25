from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme


class SessionJWTAuthenticationScheme(SimpleJWTScheme):
    target_class = "apps.accounts.authentication.SessionJWTAuthentication"

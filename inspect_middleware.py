from mcp_server import mcp_server
from starlette.middleware.trustedhost import TrustedHostMiddleware

def check_middleware():
    app = mcp_server.streamable_http_app()
    print("Middleware list:")
    for middleware in app.user_middleware:
        print(f"- {middleware.cls.__name__}: {middleware.options}")
        if middleware.cls == TrustedHostMiddleware:
            print(f"  !!! Found TrustedHostMiddleware with options: {middleware.options}")

if __name__ == "__main__":
    check_middleware()

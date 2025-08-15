from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import AuthenticationFailed

class SingleSessionAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        token_session_id = validated_token.get("session_id")
        if not token_session_id or token_session_id != user.current_session_id:
            raise AuthenticationFailed("다른 기기에서 로그인되어 세션이 종료되었습니다.")
        return user
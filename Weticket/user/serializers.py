from rest_framework import serializers
from .models import User, AgencyUser

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = '__all__'

class AgencyUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgencyUser
        fields = '__all__'
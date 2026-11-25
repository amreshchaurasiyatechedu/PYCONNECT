from django.contrib import admin

from .models import Community, CommunityMessage, Membership

admin.site.register(Community)
admin.site.register(Membership)
admin.site.register(CommunityMessage)

from django.contrib import admin
from .models import UploadedLogFile, LogEntry

admin.site.register(UploadedLogFile)
admin.site.register(LogEntry)

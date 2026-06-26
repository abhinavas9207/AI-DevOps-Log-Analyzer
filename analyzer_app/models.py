from django.db import models

class UploadedLogFile(models.Model):
    file = models.FileField(upload_to='logs/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=50, default='pending')
    
    def __str__(self):
        return f"Log File {self.id} uploaded at {self.uploaded_at}"

class LogEntry(models.Model):
    log_file = models.ForeignKey(UploadedLogFile, on_delete=models.CASCADE, related_name='entries')
    timestamp = models.CharField(max_length=100, blank=True, null=True)
    level = models.CharField(max_length=50, blank=True, null=True)
    message = models.TextField()
    is_anomaly = models.BooleanField(default=False)
    anomaly_score = models.FloatField(default=0.0)
    solution_tip = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"[{self.level}] {self.message[:50]}..."

from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout as django_logout, login as django_login
from django.contrib.auth.models import User
from .models import UploadedLogFile, LogEntry
from .ml_engine import analyze_logs
import os
from django.conf import settings

@login_required
def dashboard_view(request):
    return render(request, 'dashboard.html')

@login_required
def upload_log(request):
    if request.method == 'POST' and request.FILES.get('log_file'):
        log_file = request.FILES['log_file']
        
        # Save file to DB
        uploaded_file = UploadedLogFile.objects.create(file=log_file, status='processing')
        
        # Analyze logs
        file_path = uploaded_file.file.path
        try:
            results = analyze_logs(file_path)
            
            # Save results to DB
            log_entries = []
            for res in results:
                log_entries.append(LogEntry(
                    log_file=uploaded_file,
                    timestamp=res.get('timestamp'),
                    level=res.get('level'),
                    message=res.get('message', ''),
                    is_anomaly=res.get('is_anomaly', False),
                    anomaly_score=res.get('anomaly_score', 0.0),
                    solution_tip=res.get('solution_tip')
                ))
            
            LogEntry.objects.bulk_create(log_entries)
            uploaded_file.status = 'completed'
            uploaded_file.save()
            
            return redirect('dashboard')
        except Exception as e:
            uploaded_file.status = f'failed: {str(e)}'
            uploaded_file.save()
            return render(request, 'upload.html', {'error': str(e)})

    return render(request, 'upload.html')

@login_required
def tips_view(request):
    from django.db.models import Count
    # Fetch all unique solution tips and count occurrences
    tips_data = LogEntry.objects.filter(solution_tip__isnull=False).exclude(solution_tip='').values('solution_tip').annotate(count=Count('id')).order_by('-count')
    
    tips_list = []
    for t in tips_data:
        example = LogEntry.objects.filter(solution_tip=t['solution_tip']).first()
        tips_list.append({
            'tip': t['solution_tip'],
            'count': t['count'],
            'example_message': example.message if example else '',
            'level': example.level if example else 'UNKNOWN',
        })
        
    return render(request, 'tips.html', {'tips': tips_list})

@login_required
def dashboard_stats(request):
    """API endpoint to fetch data for the dashboard charts."""
    total_entries = LogEntry.objects.count()
    anomalies = LogEntry.objects.filter(is_anomaly=True).count()
    
    # Get recent anomalies for alerts table
    recent_anomalies = list(LogEntry.objects.filter(is_anomaly=True).order_by('-id')[:10].values(
        'timestamp', 'level', 'message', 'anomaly_score', 'solution_tip'
    ))
    
    from django.db.models import Count
    
    # Get level counts dynamically for pie chart
    level_counts = {}
    if total_entries == 0:
        level_counts = {'INFO': 0, 'WARNING': 0, 'ERROR': 0}
    else:
        level_distribution = LogEntry.objects.values('level').annotate(count=Count('id'))
        for entry in level_distribution:
            lvl = entry['level']
            if not lvl:
                lvl = 'UNKNOWN'
            lvl = lvl.upper()
            level_counts[lvl] = level_counts.get(lvl, 0) + entry['count']
        
    # Stats over time (pseudo-time series for now using IDs to simulate chronological order)
    # Ideally we'd group by actual parsed timestamp
    time_series = list(LogEntry.objects.all().order_by('id').values_list('is_anomaly', flat=True))
    
    return JsonResponse({
        'total_entries': total_entries,
        'anomalies_count': anomalies,
        'level_counts': level_counts,
        'recent_anomalies': recent_anomalies,
        'system_health': 100 if total_entries == 0 else max(0, 100 - (anomalies / total_entries * 1000)), # simple heuristic
    })

def logout_view(request):
    django_logout(request)
    return redirect('login')

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        role = request.POST.get('role', 'user')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        
        # Validation checks
        if password != confirm_password:
            return render(request, 'register.html', {
                'error': 'Passwords do not match.',
                'username': username,
                'email': email,
                'role': role
            })
            
        if User.objects.filter(username=username).exists():
            return render(request, 'register.html', {
                'error': 'Username is already taken.',
                'username': username,
                'email': email,
                'role': role
            })
            
        try:
            # Provisioning based on role selection
            if role == 'admin':
                user = User.objects.create_superuser(username=username, email=email, password=password)
            else:
                user = User.objects.create_user(username=username, email=email, password=password)
            
            # Auto login user and redirect to dashboard
            django_login(request, user)
            return redirect('dashboard')
        except Exception as e:
            return render(request, 'register.html', {
                'error': str(e),
                'username': username,
                'email': email,
                'role': role
            })
            
    return render(request, 'register.html')

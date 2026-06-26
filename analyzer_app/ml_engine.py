import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
import numpy as np
import re

def parse_log_line(line):
    """
    Parser to extract timestamp, level, and message.
    Assumes standard format: 'YYYY-MM-DD HH:MM:SS [LEVEL] Message'
    If it doesn't match, treats the whole line as a message.
    Supports case-insensitive levels and normalizes them to uppercase.
    """
    pattern = r'(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})?\s*(?:-\s*)?\[?(?P<level>INFO|WARNING|ERROR|DEBUG|CRITICAL)?\]?\s*(?:-\s*)?(?P<message>.*)'
    match = re.search(pattern, line, re.IGNORECASE)
    if match:
        data = match.groupdict()
        if data['level']:
            data['level'] = data['level'].upper()
        return data
    return {'timestamp': None, 'level': None, 'message': line.strip()}

def generate_solution(message):
    """Generates a troubleshooting tip based on common error patterns in the message."""
    if not message:
        return None
    msg_lower = message.lower()
    if 'connection refused' in msg_lower or 'timeout' in msg_lower:
        return 'Network/Connection Error: Check if the upstream service or database is running. Verify firewall rules and port availability.'
    elif 'out of memory' in msg_lower or 'oom' in msg_lower:
        return 'Resource Exhaustion: The process ran out of memory. Consider increasing RAM allocation or analyzing heap dumps for memory leaks.'
    elif 'permission denied' in msg_lower or 'access denied' in msg_lower or '403' in msg_lower:
        return 'Permissions Issue: Verify file or directory permissions (chmod/chown) and ensure the user running the process has the correct roles/IAM policies.'
    elif 'not found' in msg_lower or '404' in msg_lower:
        return 'Not Found: A requested resource or file does not exist. Verify the path, URL, or configuration mapping.'
    elif 'database' in msg_lower and ('error' in msg_lower or 'failed' in msg_lower):
        return 'Database Error: Check database connectivity, credentials, and ensure the database server is running.'
    elif 'syntax error' in msg_lower or 'exception' in msg_lower:
        return 'Code/Configuration Error: There appears to be a syntax issue or unhandled exception in the application. Review the stack trace.'
    
    return 'General Anomaly: Review the surrounding log context for clues. Check system metrics (CPU/RAM) during this timestamp.'

def analyze_logs(log_file_path):
    """
    Reads a log file, parses it, extracts features, and runs a hybrid rule/ML model.
    Returns a list of dicts representing the parsed entries with anomaly flags.
    """
    parsed_entries = []
    with open(log_file_path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            if line.strip():
                parsed_entries.append(parse_log_line(line.strip()))
                
    if not parsed_entries:
        return []

    df = pd.DataFrame(parsed_entries)
    
    # 1. Rule-based / Keyword-based anomaly detection
    # Standard log levels that represent anomalies
    rule_anomalies = df['level'].isin(['ERROR', 'CRITICAL'])
    
    # Keyword-based anomalies (errors/failures in the message)
    error_keywords = [
        'connection refused', 'timeout', 'out of memory', 'oom', 
        'permission denied', 'access denied', '403', 'not found', '404', 
        'database error', 'database failed', 'syntax error', 'exception', 
        'crash', 'failed to connect', 'critical'
    ]
    keyword_pattern = '|'.join(error_keywords)
    keyword_anomalies = df['message'].fillna('').str.lower().str.contains(keyword_pattern, regex=True)
    
    # Total rule-based anomalies
    df['is_rule_anomaly'] = rule_anomalies | keyword_anomalies
    
    # 2. ML-based anomaly detection (Isolation Forest with TF-IDF)
    df['is_ml_anomaly'] = False
    df['anomaly_score'] = 0.0
    
    if len(df) >= 5:
        try:
            # TF-IDF of messages
            vectorizer = TfidfVectorizer(max_features=50, stop_words='english', token_pattern=r'\b\w+\b')
            tfidf_matrix = vectorizer.fit_transform(df['message'].fillna('')).toarray()
            
            # Level encoding
            level_map = {'DEBUG': 0, 'INFO': 1, 'WARNING': 2, 'ERROR': 3, 'CRITICAL': 4}
            level_nums = df['level'].map(level_map).fillna(1).values.reshape(-1, 1)
            
            # Combine TF-IDF features and level numbers
            X = np.hstack((tfidf_matrix, level_nums))
            
            # Fit Isolation Forest
            model = IsolationForest(contamination=0.05, random_state=42)
            preds = model.fit_predict(X)
            scores = model.decision_function(X)
            
            df['is_ml_anomaly'] = preds == -1
            df['anomaly_score'] = scores
        except Exception:
            # Fallback if fit fails
            pass
            
    # Combine rule-based and ML-based anomalies.
    # Exclude DEBUG level from being flagged as ML anomalies to avoid false alarms.
    df['is_anomaly'] = df['is_rule_anomaly'] | (df['is_ml_anomaly'] & (df['level'] != 'DEBUG'))
    
    # Generate solutions for anomalies
    df['solution_tip'] = df.apply(
        lambda row: generate_solution(row['message']) if row['is_anomaly'] else None, 
        axis=1
    )
    
    # Cleanup temporary columns and NaNs
    df = df.drop(columns=['is_rule_anomaly', 'is_ml_anomaly'])
    df = df.replace({np.nan: None})
    
    # Convert back to list of dicts
    return df.to_dict('records')

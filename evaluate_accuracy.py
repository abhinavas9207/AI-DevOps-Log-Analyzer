import sys
import os
import pandas as pd

# Add current directory to path to import analyzer_app
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from analyzer_app.ml_engine import analyze_logs

def evaluate_accuracy(log_file_path):
    print(f"\n=======================================================")
    print(f"Evaluating log file: {log_file_path}")
    print(f"=======================================================")
    results = analyze_logs(log_file_path)
    if not results:
        print("No log entries found or failed to analyze.")
        return
    
    tp, fp, fn, tn = 0, 0, 0, 0
    print(f"{'Line':<5} | {'Level':<10} | {'Message (truncated)':<45} | {'Actual':<6} | {'Pred':<5} | {'Result':<18}")
    print("-" * 102)
    
    for idx, entry in enumerate(results, 1):
        # Ground truth: ERROR and CRITICAL levels are true anomalies
        actual_anomaly = entry['level'] in ['ERROR', 'CRITICAL']
        predicted_anomaly = entry['is_anomaly']
        
        if actual_anomaly and predicted_anomaly:
            status = "True Positive (TP)"
            tp += 1
        elif not actual_anomaly and predicted_anomaly:
            status = "False Positive (FP)"
            fp += 1
        elif actual_anomaly and not predicted_anomaly:
            status = "False Negative (FN)"
            fn += 1
        else:
            status = "True Negative (TN)"
            tn += 1
            
        msg_trunc = entry['message'][:42] + ("..." if len(entry['message']) > 42 else "")
        lvl = entry['level'] or 'UNKNOWN'
        act_str = "YES" if actual_anomaly else "NO"
        pred_str = "YES" if predicted_anomaly else "NO"
        print(f"{idx:<5} | {lvl:<10} | {msg_trunc:<45} | {act_str:<6} | {pred_str:<5} | {status:<18}")
        
    # Calculate metrics
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
    
    print("\n--- Accuracy Metrics Summary ---")
    print(f"Total Lines        : {len(results)}")
    print(f"True Positives (TP): {tp}  (Actual anomalies correctly flagged)")
    print(f"False Positives(FP): {fp}  (Normal lines flagged as anomalies)")
    print(f"False Negatives(FN): {fn}  (Actual anomalies missed)")
    print(f"True Negatives (TN): {tn}  (Normal lines correctly ignored)")
    print(f"Precision          : {precision:.2%}")
    print(f"Recall             : {recall:.2%}")
    print(f"F1-Score           : {f1:.2%}")
    print("---------------------------------")

if __name__ == '__main__':
    evaluate_accuracy("media/logs/project.log")
    evaluate_accuracy("media/logs/project1.log")

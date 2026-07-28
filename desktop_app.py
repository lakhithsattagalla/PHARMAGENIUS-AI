import sys
import os
import subprocess
import time
import webbrowser
import socket

def is_server_running(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.connect(('127.0.0.1', port))
        s.close()
        return True
    except socket.error:
        return False

def main():
    print("Launching PharmaGenius AI & E-Commerce Apps...")
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    # 1. Start the main staff app server on port 5000 if closed
    if not is_server_running(5000):
        print("Starting staff admin server...")
        app_path = os.path.join(script_dir, "app.py")
        subprocess.Popen([sys.executable, app_path], 
                         stdout=subprocess.DEVNULL, 
                         stderr=subprocess.DEVNULL,
                         cwd=script_dir,
                         creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
        
    # 2. Start the customer online service server on port 5001 if closed
    if not is_server_running(5001):
        print("Starting customer online store server...")
        customer_path = os.path.join(script_dir, "customer_app.py")
        subprocess.Popen([sys.executable, customer_path], 
                         stdout=subprocess.DEVNULL, 
                         stderr=subprocess.DEVNULL,
                         cwd=script_dir,
                         creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
        
    # Wait a brief moment for ports to bind
    for _ in range(15):
        time.sleep(0.5)
        if is_server_running(5000) and is_server_running(5001):
            break
                
    # 3. Launch both apps in Chrome App Mode (borderless desktop windows)
    launched = False
    if sys.platform == 'win32':
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")
        ]
        for path in chrome_paths:
            if os.path.exists(path):
                print("Launching in Chrome App Mode...")
                # Open Staff POS Panel
                subprocess.Popen([path, "--app=http://127.0.0.1:5000"])
                # Open Customer Online Service Portal
                subprocess.Popen([path, "--app=http://127.0.0.1:5001"])
                launched = True
                break
                
    if not launched:
        # Fallback to default browser
        print("Opening in default browser...")
        webbrowser.open("http://127.0.0.1:5000")
        webbrowser.open("http://127.0.0.1:5001")

if __name__ == "__main__":
    main()

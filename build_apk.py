import os
import sys
import zipfile
import urllib.request
import subprocess
import shutil

# Local paths inside pharmacy management
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BUILD_TOOLS_DIR = os.path.join(BASE_DIR, ".build_tools")
JDK_DIR = os.path.join(BUILD_TOOLS_DIR, "jdk")
GRADLE_DIR = os.path.join(BUILD_TOOLS_DIR, "gradle")
SDK_DIR = os.path.join(BUILD_TOOLS_DIR, "sdk")
CMDLINE_TOOLS_DIR = os.path.join(SDK_DIR, "cmdline-tools")
LATEST_TOOLS_DIR = os.path.join(CMDLINE_TOOLS_DIR, "latest")
ANDROID_APP_DIR = os.path.join(BASE_DIR, "android_app")
ANDROID_STAFF_APP_DIR = os.path.join(BASE_DIR, "android_staff_app")

# Download URLs for Windows (portable zips)
JDK_URL = "https://download.visualstudio.microsoft.com/download/pr/e923d809-9553-4b01-87d4-b201c682b08d/c60353c18a0659148df842ecbf1710f1/microsoft-jdk-17.0.10-windows-x64.zip"
SDK_URL = "https://dl.google.com/android/repository/commandlinetools-win-10406996_latest.zip"
GRADLE_URL = "https://services.gradle.org/distributions/gradle-8.0-bin.zip"

def download_progress(block_num, block_size, total_size):
    read_so_far = block_num * block_size
    if total_size > 0:
        percent = min(100, read_so_far * 100 // total_size)
        sys.stdout.write(f"\rDownloading... {percent}% ({read_so_far // (1024*1024)}MB / {total_size // (1024*1024)}MB)")
        sys.stdout.flush()
    else:
        sys.stdout.write(f"\rDownloading... {read_so_far // (1024*1024)}MB")
        sys.stdout.flush()

def download_and_extract(url, target_dir, name):
    os.makedirs(BUILD_TOOLS_DIR, exist_ok=True)
    zip_path = os.path.join(BUILD_TOOLS_DIR, f"{name}.zip")
    
    if not os.path.exists(target_dir):
        if not os.path.exists(zip_path):
            print(f"\nFetching {name} from {url}...")
            urllib.request.urlretrieve(url, zip_path, download_progress)
            print(f"\n{name} download completed.")
        
        print(f"Extracting {name} to {target_dir}...")
        os.makedirs(target_dir, exist_ok=True)
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(target_dir)
        print(f"{name} extraction completed.")
        
        # Clean up zip file to save space
        try:
            os.remove(zip_path)
        except OSError:
            pass
    else:
        print(f"{name} already downloaded and extracted.")

def setup_sdk_structure():
    # Android sdkmanager expects cmdline-tools to live at sdk/cmdline-tools/latest
    # The zip extracts a top-level 'cmdline-tools' folder
    temp_extract = os.path.join(BUILD_TOOLS_DIR, "sdk_temp")
    if not os.path.exists(LATEST_TOOLS_DIR):
        download_and_extract(SDK_URL, temp_extract, "android-sdk-cmdline-tools")
        
        os.makedirs(CMDLINE_TOOLS_DIR, exist_ok=True)
        src_dir = os.path.join(temp_extract, "cmdline-tools")
        if os.path.exists(src_dir):
            shutil.move(src_dir, LATEST_TOOLS_DIR)
            
        # Clean up temp
        shutil.rmtree(temp_extract, ignore_errors=True)
        print("Android SDK command-line tools directory structured correctly.")
    else:
        print("Android SDK command-line tools already configured.")

def write_sdk_licenses():
    # Preset standard Android SDK licenses to bypass interactive prompts
    licenses_dir = os.path.join(SDK_DIR, "licenses")
    os.makedirs(licenses_dir, exist_ok=True)
    
    license_file = os.path.join(licenses_dir, "android-sdk-license")
    license_hashes = [
        "8933bad161b7824b54f35002901e65ee7db47474",
        "2433b2a0c3b688d01157c16fc3776a940f782e90",
        "d56f5187479451eabf066787c7b9922370c176a4"
    ]
    
    with open(license_file, "w") as f:
        f.write("\n".join(license_hashes))
    print("Pre-approved Android SDK licenses.")

def accept_all_licenses(sdkmanager_cmd, sdk_dir, env):
    print("Accepting all Android SDK licenses...")
    p = subprocess.Popen(
        [sdkmanager_cmd, f"--sdk_root={sdk_dir}", "--licenses"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env
    )
    try:
        # Send a stream of 'y\n' to cover all potential license prompts
        stdout, stderr = p.communicate(input="y\ny\ny\ny\ny\ny\ny\ny\ny\ny\n", timeout=30)
        print("Licenses accepted successfully.")
    except subprocess.TimeoutExpired:
        p.kill()
        print("License acceptance timed out.")

def find_jdk_home():
    # OpenJDK zip wraps everything in a folder (e.g. jdk-17.0.10+7)
    for item in os.listdir(JDK_DIR):
        full_path = os.path.join(JDK_DIR, item)
        if os.path.isdir(full_path) and os.path.exists(os.path.join(full_path, "bin")):
            return full_path
    return JDK_DIR

def find_gradle_bin():
    # Gradle zip wraps everything in a folder (e.g. gradle-8.0)
    for item in os.listdir(GRADLE_DIR):
        full_path = os.path.join(GRADLE_DIR, item)
        if os.path.isdir(full_path) and os.path.exists(os.path.join(full_path, "bin")):
            return os.path.join(full_path, "bin", "gradle.bat")
    return os.path.join(GRADLE_DIR, "bin", "gradle.bat")

def main():
    print("=== Starting Portable Android APK Build Environment Setup ===")
    
    # 1. Download and extract portable tools
    download_and_extract(JDK_URL, JDK_DIR, "openjdk-17")
    setup_sdk_structure()
    download_and_extract(GRADLE_URL, GRADLE_DIR, "gradle-8.0")
    
    write_sdk_licenses()
    
    # 2. Identify executable paths
    java_home = find_jdk_home()
    gradle_cmd = find_gradle_bin()
    sdkmanager_cmd = os.path.join(LATEST_TOOLS_DIR, "bin", "sdkmanager.bat")
    
    print(f"\nConfigured JDK path: {java_home}")
    print(f"Configured Gradle path: {gradle_cmd}")
    print(f"Configured sdkmanager path: {sdkmanager_cmd}")
    
    # Set environment variables for subprocesses
    env = os.environ.copy()
    env["JAVA_HOME"] = java_home
    env["PATH"] = f"{os.path.join(java_home, 'bin')};{env['PATH']}"
    env["ANDROID_HOME"] = SDK_DIR
    
    # Accept all SDK licenses programmatically
    accept_all_licenses(sdkmanager_cmd, SDK_DIR, env)
    
    # 3. Accept licenses and install platform tools / platforms
    print("\nInstalling Android platforms;android-33, build-tools;33.0.2...")
    sdk_install_cmd = [
        sdkmanager_cmd,
        f"--sdk_root={SDK_DIR}",
        "platforms;android-33",
        "build-tools;33.0.2",
        "platform-tools"
    ]
    
    # Run sdkmanager to download required SDK modules
    subprocess.run(sdk_install_cmd, env=env, check=True)
    print("Android SDK packages installed successfully.")
    
    # 4. Write local.properties for the Android projects
    sdk_path_escaped = SDK_DIR.replace("\\", "/")
    for app_dir in [ANDROID_APP_DIR, ANDROID_STAFF_APP_DIR]:
        local_properties_path = os.path.join(app_dir, "local.properties")
        with open(local_properties_path, "w") as f:
            f.write(f"sdk.dir={sdk_path_escaped}\n")
    print(f"Created local.properties files pointing to: {sdk_path_escaped}")
    
    # 5. Compile the apps using local Gradle
    for app_dir, apk_name in [(ANDROID_APP_DIR, "PharmaGeniusStore.apk"), (ANDROID_STAFF_APP_DIR, "PharmaGeniusPOS.apk")]:
        print(f"\nCompiling Android APK using Gradle in {os.path.basename(app_dir)}...")
        build_cmd = [
            gradle_cmd,
            "clean",
            "assembleDebug"
        ]
        
        subprocess.run(build_cmd, env=env, cwd=app_dir, check=True)
        
        # 6. Locate output APK
        apk_out_dir = os.path.join(app_dir, "app", "build", "outputs", "apk", "debug")
        apk_file = os.path.join(apk_out_dir, "app-debug.apk")
        
        if os.path.exists(apk_file):
            dest_apk = os.path.join(BASE_DIR, apk_name)
            shutil.copy(apk_file, dest_apk)
            print(f"\n=======================================================")
            print(f"BUILD SUCCESSFUL for {apk_name}!")
            print(f"APK created at: {dest_apk}")
            print(f"=======================================================")
        else:
            print(f"\nBuild completed in {os.path.basename(app_dir)} but could not locate output APK file.")

if __name__ == "__main__":
    main()

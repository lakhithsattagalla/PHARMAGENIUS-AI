package com.rxhealth.store;

import android.content.Context;
import android.content.DialogInterface;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.util.Patterns;
import android.view.View;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Toast;

import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;

public class MainActivity extends AppCompatActivity {

    private static final String PREFS_NAME = "RxHealthPrefs";
    private static final String KEY_SERVER_URL = "server_url";

    private WebView webView;
    private LinearLayout layoutSetup;
    private EditText editServerUrl;
    private Button btnConnect;
    private SharedPreferences sharedPreferences;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        webView = findViewById(R.id.webview);
        layoutSetup = findViewById(R.id.layout_setup);
        editServerUrl = findViewById(R.id.edit_server_url);
        btnConnect = findViewById(R.id.btn_connect);

        sharedPreferences = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);

        // Configure WebView settings
        setupWebView();

        // Check if server URL is already saved
        String savedUrl = sharedPreferences.getString(KEY_SERVER_URL, null);
        if (savedUrl != null) {
            loadStoreUrl(savedUrl);
        } else {
            showSetupView();
        }

        btnConnect.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                handleConnection();
            }
        });
    }

    private void setupWebView() {
        WebSettings webSettings = webView.getSettings();
        webSettings.setJavaScriptEnabled(true);
        webSettings.setDomStorageEnabled(true);
        webSettings.setDatabaseEnabled(true);
        webSettings.setLoadWithOverviewMode(true);
        webSettings.setUseWideViewPort(true);
        webSettings.setSupportZoom(true);
        webSettings.setBuiltInZoomControls(true);
        webSettings.setDisplayZoomControls(false);

        // Force links to open in WebView instead of external browser
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageStarted(WebView view, String url, Bitmap favicon) {
                super.onPageStarted(view, url, favicon);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                // Ignore internal assets/favicon errors, only show connection errors for main page
                if (request.isForMainFrame()) {
                    Toast.makeText(MainActivity.this, "Connection Error: Cannot reach server", Toast.LENGTH_LONG).show();
                    showSetupView();
                }
            }
        });

        webView.setWebChromeClient(new WebChromeClient());
    }

    private void showSetupView() {
        webView.setVisibility(View.GONE);
        layoutSetup.setVisibility(View.VISIBLE);
        
        // Pre-fill input with saved URL or default hint
        String savedUrl = sharedPreferences.getString(KEY_SERVER_URL, "");
        if (!savedUrl.isEmpty()) {
            editServerUrl.setText(savedUrl);
        } else {
            editServerUrl.setText("http://192.168.1.100:5001");
        }
    }

    private void handleConnection() {
        String inputUrl = editServerUrl.getText().toString().trim();

        if (inputUrl.isEmpty()) {
            Toast.makeText(this, "Please enter a server URL", Toast.LENGTH_SHORT).show();
            return;
        }

        // Auto prefix http if missing
        if (!inputUrl.startsWith("http://") && !inputUrl.startsWith("https://")) {
            inputUrl = "http://" + inputUrl;
        }

        // Validate URL format
        if (!Patterns.WEB_URL.matcher(inputUrl).matches()) {
            Toast.makeText(this, "Invalid URL format. Ex: http://192.168.1.100:5001", Toast.LENGTH_SHORT).show();
            return;
        }

        // Save URL persistently
        sharedPreferences.edit().putString(KEY_SERVER_URL, inputUrl).apply();

        loadStoreUrl(inputUrl);
    }

    private void loadStoreUrl(String url) {
        layoutSetup.setVisibility(View.GONE);
        webView.setVisibility(View.VISIBLE);
        webView.loadUrl(url);
        Toast.makeText(this, "Connecting to: " + url, Toast.LENGTH_SHORT).show();
    }

    @Override
    public void onBackPressed() {
        if (webView.getVisibility() == View.VISIBLE && webView.canGoBack()) {
            webView.goBack();
        } else {
            // If at the homepage of WebView or in Setup screen, prompt options dialog
            showExitOrSettingsDialog();
        }
    }

    private void showExitOrSettingsDialog() {
        AlertDialog.Builder builder = new AlertDialog.Builder(this);
        builder.setTitle("PharmaGenius AI");
        builder.setMessage("Choose an action:");
        
        builder.setPositiveButton("Exit App", new DialogInterface.OnClickListener() {
            @Override
            public void onClick(DialogInterface dialog, int which) {
                finish();
            }
        });

        if (webView.getVisibility() == View.VISIBLE) {
            builder.setNeutralButton("Configure Server", new DialogInterface.OnClickListener() {
                @Override
                public void onClick(DialogInterface dialog, int which) {
                    showSetupView();
                }
            });
        }

        builder.setNegativeButton("Cancel", new DialogInterface.OnClickListener() {
            @Override
            public void onClick(DialogInterface dialog, int which) {
                dialog.dismiss();
            }
        });

        builder.show();
    }
}

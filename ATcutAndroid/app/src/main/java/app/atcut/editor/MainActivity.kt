package app.atcut.editor

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color

class MainActivity : ComponentActivity() {
    private val vm: EditorViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Prefs.init(this)
        loadWords(this)
        if (intent.getBooleanExtra("check_cutout", false)) checkPersonFinder()
        enableEdgeToEdge(SystemBarStyle.dark(android.graphics.Color.TRANSPARENT), SystemBarStyle.dark(android.graphics.Color.TRANSPARENT))
        setContent {
            MaterialTheme(colorScheme = darkColorScheme(primary = Mint, onPrimary = Color.Black, surface = Panel, surfaceContainerHigh = Panel, background = Bg)) {
                // Keep the screen on while something long is running.
                LaunchedEffect(vm.busy != null) {
                    if (vm.busy != null) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                    else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                }
                Box(Modifier.fillMaxSize().background(Bg).safeDrawingPadding()) {
                    when {
                        vm.settingsOpen -> SettingsScreen { vm.settingsOpen = false }
                        vm.opened -> EditorScreen(vm)
                        else -> Home(vm)
                    }
                }
                vm.message?.let { text ->
                    AlertDialog(
                        onDismissRequest = { vm.message = null },
                        text = { Text(text) },
                        confirmButton = { TextAction("OK", { vm.message = null }) },
                    )
                }
            }
        }
    }

    override fun onStop() {
        super.onStop()
        if (!isChangingConfigurations) vm.background()
    }
}

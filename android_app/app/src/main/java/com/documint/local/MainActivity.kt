package com.documint.local

import android.graphics.Bitmap
import android.graphics.pdf.PdfDocument
import android.graphics.pdf.PdfRenderer
import android.net.Uri
import android.os.Bundle
import android.os.ParcelFileDescriptor
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import java.io.File
import java.io.FileOutputStream

/**
 * DocuMint Local (Android)
 * Processes and stores all PDFs strictly on-device in app-private local storage.
 */
class MainActivity : ComponentActivity() {
    private var statusText by mutableStateOf("Ready — 100% Local Storage")

    private val pickPdfLauncher = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        uri?.let { renderFirstPageLocally(it) }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Column(
                    modifier = Modifier.fillMaxSize().padding(24.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    Text("DocuMint Local", style = MaterialTheme.typography.headlineMedium)
                    Text("Offline PDF Editor, Merger & Converter. No server uploads.")
                    Button(onClick = { pickPdfLauncher.launch(arrayOf("application/pdf")) }) {
                        Text("Open Local PDF")
                    }
                    Text(statusText)
                }
            }
        }
    }

    private fun renderFirstPageLocally(uri: Uri) {
        val pfd: ParcelFileDescriptor? = contentResolver.openFileDescriptor(uri, "r")
        pfd?.use { descriptor ->
            val renderer = PdfRenderer(descriptor)
            if (renderer.pageCount > 0) {
                val page = renderer.openPage(0)
                val bitmap = Bitmap.createBitmap(page.width, page.height, Bitmap.Config.ARGB_8888)
                page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                val outFile = File(filesDir, "local_preview.png")
                FileOutputStream(outFile).use { out ->
                    bitmap.compress(Bitmap.CompressFormat.PNG, 100, out)
                }
                page.close()
                statusText = "Saved local preview: ${outFile.absolutePath}"
            }
            renderer.close()
        }
    }
}

KOGKOG VOICE STUDIO - WINDOWS

1. Install Python 3.10+ from https://www.python.org/downloads/ (check Add Python to PATH).
2. Extract this ZIP to a folder.
3. Rename .env.example to .env (enable filename extensions in Windows Explorer).
4. Open .env with Notepad. Replace put_your_private_key_here with your OpenAI API key. Save.
5. Double-click START_WINDOWS.bat. It installs the OpenAI Python library, starts the server and opens the browser.
6. Paste ONLY the spoken Tagalog narration into the script box (not scene prompts).
7. Start with Coral voice and 1.00x speed, then click Generate MP3.
8. Listen, then Download MP3. Files also remain in the outputs folder.

SECURITY: Never upload or share your .env file. This app binds to localhost (127.0.0.1) only.
API charges: Uses your OpenAI API billing, separate from ChatGPT subscriptions.
LONG SCRIPTS: If the script exceeds one audio segment, install FFmpeg and add it to your Windows PATH; restart the app. Download from https://ffmpeg.org/download.html
NOTES: Speech voices do not have a guaranteed gender switch. Test Coral, Nova and Shimmer. Filipino pronunciation and age impression are not guaranteed.
If the browser opens before the server is ready, refresh the page.
Stop the server by closing the black terminal window or pressing Ctrl+C.

PITCH ADJUSTMENT (v2)
- Use the Voice pitch slider (0 = original, +1.5 to +2.5 recommended).
- Pitch adjustments require FFmpeg installed and available in PATH.
- Install with winget install Gyan.FFmpeg (or install from ffmpeg.org), then restart START_WINDOWS.bat.
- Pitch processing preserves approximate duration, but high settings may introduce artifacts.
- Pitch is applied after speech generation and does not require a separate OpenAI request.

PITCH ADJUSTMENT (v3)
- Range expanded to -4 through +12 semitones. Presets: 0, +3, +6, +9, +12.
- Default +6. For the most obvious change try +9, then +12.
- The app now provides the original MP3 alongside the adjusted audio for comparison.
- Requires FFmpeg for any nonzero pitch. The pitch shift uses sample-rate modification with tempo compensation.
- Extreme settings may sound synthetic and do not guarantee a childlike voice.
- To update, copy your existing .env into the new folder; do not share the key.

Step 1. Install FFmpeg (powershell)
winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements

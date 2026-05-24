// yt_transcript_grabber.js
//
// Extracts the transcript from a YouTube video page open in the current tab.
// Designed to be run via Claude in Chrome's `javascript_tool` after navigating
// to a `youtube.com/watch?v=...` URL.
//
// Returns: { filename, length, segments, downloaded: true } on success
//          { error: "no Show transcript button" } if captions are disabled
//          { error: "transcript did not render" } if YouTube's UI doesn't load segments
//
// The transcript is written to the user's Downloads folder with a timestamped
// filename (yt_tx_<Date.now()>.txt) so multiple invocations don't collide.
// Always read back using the `filename` returned by this script — never a
// hardcoded name.
//
// Why this approach: YouTube transcripts run 5k–30k characters and exceed
// `javascript_tool`'s ~1000-char return-value cap. We build the string in the
// page, write it to disk via Blob download, then read it back via Filesystem
// in one round trip.

new Promise(resolve => {
  // 1. Click "Show transcript"
  const buttons = Array.from(document.querySelectorAll('button, ytd-button-renderer button, tp-yt-paper-button'));
  const showTx = buttons.find(b => /show transcript/i.test(b.textContent || b.getAttribute('aria-label') || ''));
  if (!showTx) {
    resolve({ error: 'no Show transcript button — captions probably disabled' });
    return;
  }
  showTx.scrollIntoView();
  showTx.click();

  // 2. Wait for segments to render, then download with a timestamped name
  let attempts = 0;
  const tick = () => {
    attempts++;
    const segs = document.querySelectorAll('ytd-transcript-segment-renderer');
    if (segs.length > 0) {
      const lines = Array.from(segs).map(s => {
        const ts = s.querySelector('.segment-timestamp')?.textContent.trim() || '';
        const tx = s.querySelector('.segment-text, yt-formatted-string.segment-text')?.textContent.trim() || '';
        return `${ts}  ${tx}`;
      });
      const full = lines.join('\n');
      const blob = new Blob([full], { type: 'text/plain' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      const stamp = Date.now();
      const filename = `yt_tx_${stamp}.txt`;
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      // CRITICAL: return the filename so the next round trip reads the right file
      resolve({ segments: segs.length, length: full.length, filename, downloaded: true });
    } else if (attempts > 25) {
      resolve({ segments: 0, error: 'transcript did not render after 5s' });
    } else {
      setTimeout(tick, 200);
    }
  };
  tick();
});

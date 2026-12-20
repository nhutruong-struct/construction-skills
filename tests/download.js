// Shared by the browser tests. Not a test itself: run-pages.js only runs the *.cjs files.
'use strict';

let retries = 0;

/**
 * Click a control and return the Playwright download it starts.
 *
 * Headless Chromium on Linux occasionally drops an anchor download after a burst of them,
 * although the page's click handler ran. Click again, as a user would. When `name` is
 * given, only a download with that file name is accepted, so a late download from an
 * earlier attempt cannot be mistaken for another file.
 */
async function clickDownload(page, control, name, {attempts = 3, timeout = 5000} = {}) {
  const predicate = name ? item => item.suggestedFilename() === name : () => true;
  for (let attempt = 1; ; attempt++) {
    const waiting = page.waitForEvent('download', {predicate, timeout});
    waiting.catch(() => {});
    await control.click();
    try {
      return await waiting;
    } catch (error) {
      if (attempt >= attempts) {
        throw new Error(`${name || 'download'}: no download after ${attempt} clicks`, {cause: error});
      }
      retries++;
    }
  }
}

module.exports = {clickDownload, repeatedClicks: () => retries};

const { spawn } = require('child_process');
const path = require('path');




const PYTHON_BIN = process.env.PYTHON_BIN || 'python3';
const SCRIPT_PATH = path.join(__dirname, '..', 'scraper', 'wikipedia_scraper.py');
const TIMEOUT_MS = Number(process.env.SCRAPER_TIMEOUT_MS) || 20000;
const MAX_SDTOUT_BYTES = Number(process.env.SCRAPER_MAX_STDOUT_BYTES) || 10 * 1024 * 1024; // 10 MB



/**
 * Runs the Python scraper as a child process and resolves with its parsed
 * JSON output. Rejects on timeout, spawn failure, non-zero exit with no
 * parseable JSON, or malformed JSON output.
 *
 * @param {string} url - Wikipedia file page URL to scrape
 * @returns {Promise<object>} scraped data (may itself contain an `error` key
 *   if the Python side reported a network/parsing error but still exited
 *   with a JSON payload)
 */
function scrapeWikipediaFile(url) {
  return new Promise((resolve, reject) => {
    const proc = spawn(PYTHON_BIN, [SCRIPT_PATH, '--json', url]);

    let stdout = '';
    let stderr = '';
    let settled = false;

    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      proc.kill('SIGKILL');
      reject(new Error('Scraper process timed out'));
    }, TIMEOUT_MS);

    proc.stdout.on('data', (chunk) => {
      stdout += chunk.toString();
    });

    proc.stderr.on('data', (chunk) => {
      stderr += chunk.toString();
    });

    proc.on('error', (err) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      reject(new Error(`Failed to start scraper process: ${err.message}`));
    });

    proc.on('close', (code) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);

      const trimmed = stdout.trim();

      // The script prints valid JSON on both success (exit 0) and a handled
      // scrape error (exit 1), so try to parse first regardless of exit code.
      if (trimmed) {
        try {
          const data = JSON.parse(trimmed);
          return resolve(data);
        } catch (parseErr) {
          return reject(
            new Error(`Failed to parse scraper output: ${parseErr.message}`)
            
          );
        }
      }

      // No stdout at all — something went wrong before the script could
      // produce output (e.g. missing dependency, uncaught exception).
      reject(
        new Error(
          stderr.trim() || `Python process exited with code ${code} and no output`
        )
      );
    });
  });
}

module.exports = { scrapeWikipediaFile };
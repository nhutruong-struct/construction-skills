// Run every standalone browser test. Any failed child fails the job.
const {readdirSync} = require('node:fs');
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const pages = readdirSync(__dirname).filter(file => file.endsWith('.cjs')).sort();
if (!pages.length) throw new Error('No browser tests');
for (const page of pages) {
  console.log(page);
  const {status, error} = spawnSync(process.execPath,
    [path.join(__dirname, page), process.env.PYTHON || 'python'],
    {stdio: 'inherit', cwd: path.dirname(__dirname)});
  if (error) throw error;
  if (status !== 0) process.exit(status || 1);
}

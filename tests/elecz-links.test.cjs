// Every link that takes a visitor to Elecz carries utm_source=cheapesthours.
// Price requests, embedded maps and llms.txt are not visitor links.
const fs = require('fs'), path = require('path');
const root = path.join(__dirname, '..');
const pages = fs.readdirSync(root, { recursive: true }).map(String)
  .filter((f) => f.endsWith('.html') && !/(^|[\\/])(\.git|node_modules|docs)[\\/]/.test(f));
let links = 0;
const missing = [];
for (const file of pages) {
  const html = fs.readFileSync(path.join(root, file), 'utf8');
  for (const [url] of html.matchAll(/https:\/\/(?:www\.)?elecz\.com[^"'\\<>\s]*/g)) {
    if (/\/signal\/|\/embed(?:$|\?)/.test(url)) continue;
    links++;
    // The Australian region link is completed in the browser.
    if (file.startsWith('australia') && url === 'https://elecz.com/data/au/' &&
      html.includes("a.href='https://elecz.com/data/au/'+zone.slice(3).toLowerCase()+'/?utm_source=cheapesthours'")) continue;
    if (new URL(url.replaceAll('&amp;', '&')).searchParams.get('utm_source') !== 'cheapesthours') missing.push(`${file}: ${url}`);
  }
}
if (!links || missing.length) { console.error(missing.join('\n') || 'No links found'); process.exit(1); }
console.log(`PASS: ${links} links to Elecz carry utm_source=cheapesthours`);

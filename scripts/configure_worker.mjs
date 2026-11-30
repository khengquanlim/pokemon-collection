import { readFile, writeFile } from 'node:fs/promises';

const configPath = new URL('../wrangler.toml', import.meta.url);
const placeholder = '00000000-0000-0000-0000-000000000000';
const databaseId = process.env.D1_DATABASE_ID?.trim();
let config = await readFile(configPath, 'utf8');

if (process.argv[2] === '--restore') {
  const pattern = /^database_id = "([0-9a-f-]{36})"$/im;
  if (!pattern.test(config)) throw new Error('Could not find the Wrangler D1 database ID to restore.');
  config = config.replace(pattern, `database_id = "${placeholder}"`);
  await writeFile(configPath, config, 'utf8');
  process.exit(0);
}

if (!databaseId) {
  if (!config.includes(`database_id = "${placeholder}"`)) {
    throw new Error('wrangler.toml has a previously injected D1 ID. Restore it before building without D1_DATABASE_ID.');
  }
  process.exit(0);
}

if (!/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(databaseId)) {
  throw new Error('D1_DATABASE_ID must be a D1 UUID.');
}

if (!config.includes(`database_id = "${placeholder}"`)) {
  throw new Error('wrangler.toml does not contain the expected local D1 placeholder.');
}

config = config.replace(`database_id = "${placeholder}"`, `database_id = "${databaseId}"`);
await writeFile(configPath, config, 'utf8');

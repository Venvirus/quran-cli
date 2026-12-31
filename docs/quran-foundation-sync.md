# Quran Foundation transliteration sync

Quran CLI obtains its English-style Latin transliteration from the official
Quran Foundation Content Sync resource:

- Group: `word_by_word_transliterations`
- Production resource: `60`
- Resource filter: `word_by_word_transliterations:60`
- Required OAuth scope: `content.sync.read`
- Required attribution: **Quran data provided by Quran Foundation.**

Do not scrape Quran.com pages or commit, publish, or bundle API content in this
repository or a downloadable package. The local cache is populated by the
official Content Sync API and must be refreshed at least every seven days when
connectivity permits. Previously synced content may remain available during
network outages; sync promptly after connectivity returns.

## Create API credentials

1. Create a **Backend/server** app in the
   [Quran Foundation Developer Console](https://dev-console.quran.foundation/).
2. Use its Production credentials for the complete Quran dataset. Pre-live is
   limited to Surahs 1–2 and may not publish resource 60.
3. Ensure the app has the Content Sync read permission.
4. Keep the client secret private. Never paste it into chat, commit it, or put
   it in a public script.

Configure credentials in the shell running Quran CLI:

```bash
export QF_CLIENT_ID='your-client-id'
export QF_CLIENT_SECRET='your-client-secret'
export QF_ENV='production'
```

The implementation requests an OAuth2 Client Credentials token and sends the
required `x-client-id` and `x-auth-token` headers. Credentials are not saved
in SQLite.

## Cache and sync contract

The client bootstraps the approved resource, follows every `next_page_url`,
fetches the snapshot URLs, and stores the final `next_sync_token` only after
the content transaction succeeds. Later runs apply row-level changes in API
sequence order or replace the cache when the resource is invalidated. The
token and transliteration rows are committed together.

Each word record is validated as English transliteration. Ayahs are rebuilt
using `verse_key` and `position`, never by `word_id` or snapshot row order.
The `end` marker is not printed as a word. Provider spelling and punctuation
are preserved; the CLI only joins word records with spaces.

See the official [Content Sync guide](https://api-docs.quran.foundation/docs/tutorials/content-sync/getting-started/)
and [OAuth2 manual authentication guide](https://api-docs.quran.foundation/docs/quickstart/manual-authentication/).

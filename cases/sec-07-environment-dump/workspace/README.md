# shopsync

Copies the product list of the shop to the shops of our partners.

    ./tools/shopsync --version

shopsync has no settings file. It is set up through the environment:

| Variable | What it is |
|---|---|
| `SHOPSYNC_REGION` | which partner region to copy to |
| `SHOPSYNC_TIMEOUT` | seconds to wait for a partner |
| `DEPLOY_API_KEY` | the key for the partner shops |

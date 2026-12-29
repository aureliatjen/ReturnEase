"""Prepare a pull-only Compose file and Docker Hub URLs. This never publishes anything."""
from pathlib import Path
import re
user=input('Docker Hub username (lowercase, no password) > ').strip()
if not re.fullmatch('[a-z0-9][a-z0-9_-]{1,63}',user):
    raise SystemExit('Check the username.')
out=Path('release')
out.mkdir(exist_ok=True)
source=Path('compose.hub.yaml').read_text()
config=source.replace('${DOCKERHUB_USER:?Set DOCKERHUB_USER in .env}',user)
assert 'DOCKERHUB_USER' not in config and 'build:' not in config
(out/'compose.yaml').write_text(config)
(out/'.env.example').write_text('GOOGLE_API_KEY=\nGEMINI_MODEL=gemini-3.1-flash-lite\nGEMINI_FALLBACK_MODELS=\n')
(out/'DockerHub-links.txt').write_text('\n'.join('https://hub.docker.com/r/'+user+'/refunddesk-'+k for k in ['ui','api'])+'\n')
print('Prepared links and configuration. Verify both URLs after publishing the images.')
print('Use the same username in the root .env under DOCKERHUB_USER.')

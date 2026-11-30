# One-off: create the iOS in-app purchase kw_starter_pack (non-consumable, GBP 3.99) in App Store Connect.
# Safe to re-run: skips any step that is already done. Never submits anything for review.
import os, time, json, hashlib, jwt, requests
KID, ISS, P8 = os.environ['ASC_KEY_ID'], os.environ['ASC_ISSUER_ID'], os.environ['ASC_KEY_P8']
BUNDLE, PID = 'com.halfgridgames.knotwizard', 'kw_starter_pack'
B = 'https://api.appstoreconnect.apple.com'
def tok():
    now = int(time.time())
    return jwt.encode({'iss': ISS, 'iat': now, 'exp': now + 1100, 'aud': 'appstoreconnect-v1'}, P8, algorithm='ES256', headers={'kid': KID, 'typ': 'JWT'})
def api(m, path, body=None, params=None):
    r = requests.request(m, path if path.startswith('http') else B + path, params=params, json=body, headers={'Authorization': 'Bearer ' + tok()})
    if r.status_code >= 400: print('ERR', m, path, r.status_code, r.text[:1500]); r.raise_for_status()
    return r.json() if r.text else {}
app = api('GET', '/v1/apps', params={'filter[bundleId]': BUNDLE})['data'][0]['id']
iaps = api('GET', f'/v1/apps/{app}/inAppPurchasesV2', params={'limit': 200})['data']
for i in iaps: print('existing:', i['attributes']['productId'], i['attributes']['inAppPurchaseType'], i['attributes']['state'])
iap = next((i for i in iaps if i['attributes']['productId'] == PID), None)
if not iap:
    iap = api('POST', '/v2/inAppPurchases', {'data': {'type': 'inAppPurchases', 'attributes': {
        'name': "Wizard's Starter Pack", 'productId': PID, 'inAppPurchaseType': 'NON_CONSUMABLE', 'familySharable': False,
        'reviewNote': 'One-time pack: removes the ads shown between levels and adds 25 hints. Open the menu, tap Shop, scroll to Extras, tap the price on "Wizard\'s starter pack".'},
        'relationships': {'app': {'data': {'type': 'apps', 'id': app}}}}})['data']
    print('created', iap['id'])
iid = iap['id']
# localization (match the locales used by kw_remove_ads)
ref = next((i for i in iaps if i['attributes']['productId'] == 'kw_remove_ads'), None)
locs = {l['attributes']['locale'] for l in api('GET', f'/v2/inAppPurchases/{ref["id"]}/inAppPurchaseLocalizations')['data']} if ref else {'en-GB'}
have = {l['attributes']['locale'] for l in api('GET', f'/v2/inAppPurchases/{iid}/inAppPurchaseLocalizations')['data']}
for loc in sorted(locs - have):
    api('POST', '/v1/inAppPurchaseLocalizations', {'data': {'type': 'inAppPurchaseLocalizations', 'attributes': {
        'locale': loc, 'name': "Wizard's Starter Pack", 'description': 'No ads between levels plus 25 hints. One time only.'},
        'relationships': {'inAppPurchaseV2': {'data': {'type': 'inAppPurchases', 'id': iid}}}}}); print('localization', loc)
# price: GBP 3.99 base territory GBR
try: sched = api('GET', f'/v2/inAppPurchases/{iid}/iapPriceSchedule', params={'include': 'manualPrices'}); has_price = bool(sched.get('included'))
except Exception: has_price = False
if not has_price:
    url, pp = f'{B}/v2/inAppPurchases/{iid}/pricePoints', None
    params = {'filter[territory]': 'GBR', 'limit': 200}
    while url and not pp:
        j = api('GET', url, params=params); params = None
        pp = next((p for p in j['data'] if p['attributes']['customerPrice'] in ('3.99', '3.990')), None)
        url = j.get('links', {}).get('next')
    api('POST', '/v1/inAppPurchasePriceSchedules', {'data': {'type': 'inAppPurchasePriceSchedules', 'relationships': {
        'inAppPurchase': {'data': {'type': 'inAppPurchases', 'id': iid}}, 'baseTerritory': {'data': {'type': 'territories', 'id': 'GBR'}},
        'manualPrices': {'data': [{'type': 'inAppPurchasePrices', 'id': '${p0}'}]}}},
        'included': [{'type': 'inAppPurchasePrices', 'id': '${p0}', 'attributes': {'startDate': None},
                      'relationships': {'inAppPurchasePricePoint': {'data': {'type': 'inAppPurchasePricePoints', 'id': pp['id']}}}}]}); print('price set 3.99 GBP')
# availability: all territories
try: avail = api('GET', f'/v2/inAppPurchases/{iid}/inAppPurchaseAvailability')['data']
except Exception: avail = None
if not avail:
    terrs, url, params = [], f'{B}/v1/territories', {'limit': 200}
    while url:
        j = api('GET', url, params=params); params = None; terrs += [t['id'] for t in j['data']]; url = j.get('links', {}).get('next')
    api('POST', '/v1/inAppPurchaseAvailabilities', {'data': {'type': 'inAppPurchaseAvailabilities', 'attributes': {'availableInNewTerritories': True},
        'relationships': {'inAppPurchase': {'data': {'type': 'inAppPurchases', 'id': iid}}, 'availableTerritories': {'data': [{'type': 'territories', 'id': t} for t in terrs]}}}}); print('available in', len(terrs), 'territories')
# review screenshot
try: shot = api('GET', f'/v2/inAppPurchases/{iid}/appStoreReviewScreenshot')['data']
except Exception: shot = None
if not shot:
    data = open(os.path.join(os.path.dirname(__file__), 'starter-pack-review.png'), 'rb').read()
    s = api('POST', '/v1/inAppPurchaseAppStoreReviewScreenshots', {'data': {'type': 'inAppPurchaseAppStoreReviewScreenshots', 'attributes': {'fileName': 'starter-pack-review.png', 'fileSize': len(data)},
        'relationships': {'inAppPurchaseV2': {'data': {'type': 'inAppPurchases', 'id': iid}}}}})['data']
    for op in s['attributes']['uploadOperations']:
        requests.request(op['method'], op['url'], data=data[op['offset']:op['offset'] + op['length']], headers={h['name']: h['value'] for h in op['requestHeaders']}).raise_for_status()
    api('PATCH', f'/v1/inAppPurchaseAppStoreReviewScreenshots/{s["id"]}', {'data': {'type': 'inAppPurchaseAppStoreReviewScreenshots', 'id': s['id'], 'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(data).hexdigest()}}}); print('review screenshot uploaded')
time.sleep(10)
print('FINAL', json.dumps(api('GET', f'/v2/inAppPurchases/{iid}')['data']['attributes']))

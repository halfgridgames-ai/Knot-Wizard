# Submit Knot Wizard 1.2.0 (build 52) + IAP kw_starter_pack for App Review. Joseph said "send them" 1 Dec 2026 19:56 UTC.
import os, time, json, jwt, requests
KID, ISS, P8 = os.environ['ASC_KEY_ID'], os.environ['ASC_ISSUER_ID'], os.environ['ASC_KEY_P8']
BUNDLE, VER, BUILD, PID = 'com.halfgridgames.knotwizard', '1.2.0', '52', 'kw_starter_pack'
WHATS_NEW = ("The biggest Knot Wizard update yet!\n\n"
 "- Knots now pop free with combos and a satisfying shake\n"
 "- Follow the new world map and stop Snarl the imp\n"
 "- Beat a boss at the end of every world\n"
 "- New world: Misty Peaks, with mist and frozen ropes\n"
 "- Climb the endless Wizard's Tower\n"
 "- New spells: Unknot and Freeze\n"
 "- New Wizard's Starter Pack in the shop")
B = 'https://api.appstoreconnect.apple.com'
def tok():
    now = int(time.time())
    return jwt.encode({'iss': ISS, 'iat': now, 'exp': now + 1100, 'aud': 'appstoreconnect-v1'}, P8, algorithm='ES256', headers={'kid': KID, 'typ': 'JWT'})
def api(m, path, body=None, params=None, ok=()):
    r = requests.request(m, B + path, params=params, json=body, headers={'Authorization': 'Bearer ' + tok()})
    if r.status_code >= 400 and r.status_code not in ok: print('ERR', m, path, r.status_code, r.text[:2000]); r.raise_for_status()
    return r.json() if r.text else {}
app = api('GET', '/v1/apps', params={'filter[bundleId]': BUNDLE})['data'][0]['id']
# build
for i in range(30):
    bl = api('GET', '/v1/builds', params={'filter[app]': app, 'filter[version]': BUILD, 'filter[preReleaseVersion.version]': VER})['data']
    if bl and bl[0]['attributes']['processingState'] == 'VALID': break
    print('build state', bl and bl[0]['attributes']['processingState']); time.sleep(30)
build = bl[0]; print('build', build['id'], build['attributes']['processingState'], 'encryption', build['attributes'].get('usesNonExemptEncryption'))
if build['attributes'].get('usesNonExemptEncryption') is None:
    api('PATCH', f'/v1/builds/{build["id"]}', {'data': {'type': 'builds', 'id': build['id'], 'attributes': {'usesNonExemptEncryption': False}}})
# version
vers = api('GET', f'/v1/apps/{app}/appStoreVersions', params={'filter[platform]': 'IOS', 'limit': 10})['data']
for v in vers[:4]: print('version', v['attributes']['versionString'], v['attributes']['appStoreState'])
ver = next((v for v in vers if v['attributes']['versionString'] == VER), None)
if not ver:
    editable = next((v for v in vers if v['attributes']['appStoreState'] in ('PREPARE_FOR_SUBMISSION', 'DEVELOPER_REJECTED', 'REJECTED', 'METADATA_REJECTED')), None)
    if editable:
        ver = api('PATCH', f'/v1/appStoreVersions/{editable["id"]}', {'data': {'type': 'appStoreVersions', 'id': editable['id'], 'attributes': {'versionString': VER}}})['data']
    else:
        ver = api('POST', '/v1/appStoreVersions', {'data': {'type': 'appStoreVersions', 'attributes': {'platform': 'IOS', 'versionString': VER, 'releaseType': 'AFTER_APPROVAL'},
            'relationships': {'app': {'data': {'type': 'apps', 'id': app}}}}})['data']
vid = ver['id']; print('using version', vid, ver['attributes']['appStoreState'])
api('PATCH', f'/v1/appStoreVersions/{vid}/relationships/build', {'data': {'type': 'builds', 'id': build['id']}})
for loc in api('GET', f'/v1/appStoreVersions/{vid}/appStoreVersionLocalizations')['data']:
    api('PATCH', f'/v1/appStoreVersionLocalizations/{loc["id"]}', {'data': {'type': 'appStoreVersionLocalizations', 'id': loc['id'], 'attributes': {'whatsNew': WHATS_NEW}}})
    print('whatsNew set', loc['attributes']['locale'])
# IAP submission (reviewed together with the version)
iaps = api('GET', f'/v1/apps/{app}/inAppPurchasesV2', params={'limit': 200})['data']
iap = next(i for i in iaps if i['attributes']['productId'] == PID); print('iap state', iap['attributes']['state'])
if iap['attributes']['state'] == 'READY_TO_SUBMIT':
    api('POST', '/v1/inAppPurchaseSubmissions', {'data': {'type': 'inAppPurchaseSubmissions', 'relationships': {'inAppPurchaseV2': {'data': {'type': 'inAppPurchases', 'id': iap['id']}}}}}, ok=(409,))
# review submission
subs = api('GET', '/v1/reviewSubmissions', params={'filter[app]': app, 'filter[platform]': 'IOS', 'filter[state]': 'READY_FOR_REVIEW'})['data']
sub = subs[0] if subs else api('POST', '/v1/reviewSubmissions', {'data': {'type': 'reviewSubmissions', 'attributes': {'platform': 'IOS'}, 'relationships': {'app': {'data': {'type': 'apps', 'id': app}}}}})['data']
api('POST', '/v1/reviewSubmissionItems', {'data': {'type': 'reviewSubmissionItems', 'relationships': {'reviewSubmission': {'data': {'type': 'reviewSubmissions', 'id': sub['id']}}, 'appStoreVersion': {'data': {'type': 'appStoreVersions', 'id': vid}}}}}, ok=(409,))
api('PATCH', f'/v1/reviewSubmissions/{sub["id"]}', {'data': {'type': 'reviewSubmissions', 'id': sub['id'], 'attributes': {'submitted': True}}})
time.sleep(15)
print('FINAL version', api('GET', f'/v1/appStoreVersions/{vid}')['data']['attributes']['appStoreState'])
print('FINAL iap', api('GET', f'/v2/inAppPurchases/{iap["id"]}')['data']['attributes']['state'])

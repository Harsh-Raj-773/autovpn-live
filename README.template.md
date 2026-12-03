# Live VPN configs

Only the servers from [9xN/auto-ovpn](https://github.com/9xN/auto-ovpn) that answered a real
OpenVPN handshake at the last check. Dead ones are removed automatically every hour
by `prune.py` (see `.github/workflows/refresh.yml`).

**Login for every server: username `vpn`, password `vpn`.**

{TABLE}

## How to connect

**Windows / Mac (OpenVPN Connect)**
1. Install OpenVPN Connect from openvpn.net.
2. Click a config above, then **Download raw file** to save the `.ovpn`.
3. In OpenVPN Connect: **+** → **Upload File** → pick the `.ovpn`.
4. Enter username `vpn`, tick *Save password*, password `vpn`, then **Connect**.

**Android / iPhone (OpenVPN Connect app)**
1. Install OpenVPN Connect from the Play Store or App Store.
2. Open a config above on the phone, tap **Download raw file**, and open it with OpenVPN Connect
   (on iPhone: Share → OpenVPN). Or in the app: **+** → **Upload File** → pick it from Downloads/Files.
3. Username `vpn`, password `vpn`, then connect.

If a server stops working, just pick the next one in the list. Lower handshake time is usually faster for you.

## Safety
These are free volunteer servers from the VPN Gate project. The person running each one can see
your traffic's destinations and anything not encrypted. Use them to change your location or get
past a block, not for banking, logins you care about, or anything private. Always prefer sites with HTTPS.

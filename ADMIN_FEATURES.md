# Huawei B310s-927 admin features and HiLink API map

Target: B310s-927, software 21.333.01.00.393, web UI 17.100.09.00.03. Researched from the web only on 2026-12-25. No device was contacted, so **nothing here is tested on your unit**.

## How to read this

**Ev (evidence)**
| Mark | Meaning |
|---|---|
| **B** | Observed on a B310s-22, firmware 21.333.01.00.264, same web UI 17.100.09.00.03 [W] |
| **S** | Present in the salamek library source [L]. The endpoint exists on some HiLink device, not necessarily yours |
| **A** | Listed by a mobile app that claims B310 support [M] |
| **U** | **Unverified**: recalled from general HiLink knowledge, or only a name. Check with a GET first |

**Login**: `yes` = assume a logged-in session. `token` = works with only the cookie and token from `webserver/SesTokInfo` (confirmed [W]). `yes*` = confirmed rejected without login [W]. Every other `yes` is an assumption. Assume every POST needs login.

All paths are under `/api/`. **R** = GET unless marked "POST-read". **W** = POST with an `<request>…</request>` XML body and the `__RequestVerificationToken` header.

**Sources**
- [L] https://github.com/Salamek/huawei-lte-api/tree/master/huawei_lte_api (`api/<Module>.py`, `enums/`)
- [D] https://github.com/weselow/e3372-hilink-api-docs (written for the E3372)
- [W] https://github.com/WunderWungiel/huawei-b310s-root (`docs/research.md`, `scripts/phase0/webui_recon.py`)
- [M] https://github.com/alrescha79-cmd/huawei-manager-mobile (`docs/HUAWEI_LTE_API_ENDPOINTS.md`, `src/services/`)
- [P] https://manuals.plus/m/a107548219f1b7985d36044c0f47bc73e815426cd76095014c185ffccdea0259 (B310s-927 Product Description)
- [H] https://consumer.huawei.com/en/support/content/en-us00761368/ (virtual server), en-us15806328 (parental control, newer UI), en-us00773242 (Wi-Fi)

## Protocol notes
- Login: `GET user/state-login`, then `POST user/login` with `Username`, `Password`, `password_type`. Type 4 is a SHA-256 form. [L] also says the B310s-22 can offer SCRAM (`user/challenge_login`, `user/authentication_login`) even when the web UI uses legacy login.
- [L] sends some writes RSA-encrypted (`Content-Type: …;enc`, `encrypt_transmit` header, key from `webserver/publickey`): `dialup/profiles`, `pin/operate`, VPN, `wlan/wlan-guide-settings`. [M] posts `dialup/profiles` in plain XML. Which one your unit needs is **U**.
- Errors: 100002 not supported, 100003 no rights (login), 100004 busy, 108006 bad credentials, 108007 too many attempts, 125001-125003 token/session. [L][D]
- Capability discovery: `global/module-switch` (token), the `*/feature-switch` endpoints, and `GET /config/global/config.xml` (not under `/api/`; served without login [W]).

## Web console sections
The B310 has no official full menu list online that I found. This comes from the page names in [W], the product description [P] and the HiLink page list in [D]. Treat the grouping as approximate.

Home, Statistics, SMS, Phonebook (U), USSD (U), Quick setup, Mobile connection / APN profiles / network settings, Ethernet WAN (LAN/WAN port [P]), WLAN (basic, MAC filter, WPS), DHCP, Voice (RJ11 port [P]), Security (PIN, firewall, LAN IP filter, virtual server, special applications, DMZ, SIP ALG, UPnP, NAT), System (device information, settings, password, update, local update, update settings, configuration backup, restore, reboot, log).

Confirmed page files on B310 [W]: `home`, `deviceinformation`, `systemsettings`, `update`, `update_local`, `updatesettings`, `configuration`, `restore`, `logsetting`.

---

## 1. Status, signal, cell
| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| monitoring/status | R | token | ConnectionStatus (901 connected, 902 not), SignalStrength/SignalIcon, maxsignal, CurrentNetworkType(Ex), RoamingStatus, WanIPAddress, PrimaryDns, SecondaryDns, SimStatus, WifiStatus, CurrentWifiUser | B | [W][D] |
| device/signal | R | yes | rsrp, rsrq, rssi, sinr, rscp, ecio, pci, cell_id, band, mode, dlbandwidth, ulbandwidth (set varies) | S, A | [L][M] |
| net/current-plmn | R | yes | State, FullName, ShortName, Numeric, Rat | S | [L] |
| net/cell-info | R | yes | unknown | U | [L] |
| device/nbrcellinfo, device/seccellinfo | R | yes | neighbour and CA cells; aimed at newer web UIs | U | [L] |
| monitoring/converged-status | R | yes | SimState, SimLockEnable | S | [L] |
| monitoring/check-notifications | R | yes | UnreadMessage, SmsStorageFull, OnlineUpdateStatus | S | [L] |
| device/antenna_status, antenna_type, antenna_set_type, antenna_settings | R | yes | varies | U | [L][M] |
| device/antenna_set_type or antenna_settings | W | yes | `antennasettype` or `antenna_type`; values differ between sources (0 auto, 1 ext 1+2, 2 ext 1, 3 auto in [L]) | U | [L][M] |
| monitoring/best-signal-position-remind, best-position-result | R | yes | antenna placement aid on newer devices | U | [L] |

## 2. Mobile network
| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| net/net-mode | R/W | yes | `NetworkMode`, `NetworkBand` (hex), `LTEBand` (hex), in this order | S, A | [L][M] |
| net/net-mode-list | R | yes | AccessList, BandList, LTEBandList (supported values) | S | [L] |
| net/network | R/W | yes | NetworkMode, NetworkBand (different value range) | U | [L] |
| net/register | R/W | yes | `Mode` 0 auto / 1 manual, `Plmn`, `Rat` (0 2G, 2 3G, 7 4G) | S | [L] |
| net/plmn-list | R (slow scan) | yes | Networks: Numeric, FullName, Rat, State | S | [L] |
| net/reconnect | W | yes | ReconnectAction=1 | U | [L] |
| net/net-feature-switch, net/csps_state | R | yes | flags | S | [L] |
| ntwk/celllock | R (W unknown) | yes | unknown; do not write | U | [L][M] |

**NetworkMode**: `00` auto, `01` 2G, `02` 3G, `03` 4G, `0201`, `0301`, `0302`. [L]

**LTE band lock**: `LTEBand` is a bitmask in hex with no `0x`, band N = bit N-1. [L]
B1=`1`, B3=`4`, B7=`40`, B8=`80`, B28=`8000000`, B38=`2000000000`, B40=`8000000000`, all=`7FFFFFFFFFFFFFFF`.
[P] lists the 927's LTE bands as **B3 and B40 only** (2014 hardware V200R001). So the useful choices are B3=`4`, B40=`8000000000`, both=`8000000004`. Build the list from `net/net-mode-list`, not from this table.
`NetworkBand` all = `3FFFFFFF`.

## 3. Dial-up and APN
| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| dialup/connection | R/W | yes | RoamAutoConnectEnable, MaxIdelTime (sic), ConnectMode, MTU, auto_dial_switch, pdp_always_on | S | [L] |
| dialup/mobile-dataswitch | R/W | yes | dataswitch 0/1 | S, A | [L][M] |
| dialup/dial | W | yes | Action 1 connect, 0 disconnect | S | [L][D] |
| dialup/profiles | R/W | yes | SetDefault, Delete, Modify (1 new, 2 edit), Profile{Index, IsValid, Name, ApnIsStatic, ApnName, DialupNum, Username, Password, AuthMode, IpIsStatic, IpAddress, DnsIsStatic, PrimaryDns, SecondaryDns, ReadOnly, iptype} | S, A | [L][M] |
| dialup/auto-apn, apn-retry, dialup-feature-switch | R | yes | flags | U/S | [L] |

## 4. WLAN
| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| wlan/basic-settings | R/W | yes | WifiSsid, WifiChannel, WifiHide, WifiCountry, WifiMode, WifiMaxassoc, WifiTxPwrPcnt, WifiRestart | S | [L][D] |
| wlan/security-settings | R/W | yes | WifiAuthmode (OPEN, WPA2-PSK, WPA/WPA2-PSK), WifiWpaencryptionmodes (AES, TKIP, MIX), WifiWpapsk, WifiRestart | S | [L] |
| wlan/multi-basic-settings | R/W | yes | Ssids/Ssid[]{Index, WifiEnable, WifiSsid, WifiBroadcast, WifiAuthmode, WifiWpapsk, wifiisguestnetwork, wifiguestofftime, ID}, WifiRestart. [M] encrypts the PSK | S, A | [L][M] |
| wlan/guesttime-setting | R/W | yes | extendtime | U | [M] |
| wlan/multi-macfilter-settings(-ex) | R/W | yes | Ssids/Ssid[]{Index, WifiMacFilterStatus (0 off U, 1 allow, 2 deny), WifiMacFilterMac0…, wifihostname0…} | S | [L] |
| wlan/mac-filter | R/W | yes | wifihostname, WifiMacFilterMac | U | [L] |
| wlan/host-list | R | yes | Host[]{MacAddress, IpAddress, HostName, AssociatedTime} | S | [L][M] |
| wlan/station-information, wifiscanresult, wififrequence | R | yes | unknown | U | [L] |
| wlan/wps, wps-switch, wps-pbc, wps-appin | R/W | yes | WPSMode, ssidindex; appinenable; wpsappintype, wpsappin | S | [L] |
| wlan/handover-setting, wifi-feature-switch | R/(W) | yes | Handover; flags | S | [L] |

## 5. LAN, DHCP, routing
| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| dhcp/settings | R/W | yes | DhcpIPAddress, DhcpLanNetmask, DhcpStatus, DhcpStartIPAddress, DhcpEndIPAddress, DhcpLeaseTime, DnsStatus, PrimaryDns, SecondaryDns, ShowDnsSetting | S, A | [L][M] |
| lan/HostInfo, system/HostInfo | R | yes | Hosts/Host[] (wired and wireless) | S | [L] |
| dhcp/static-addr-info, dhcp-host-info, static-arp-info | R (W unknown) | yes | unknown, so static leases are not confirmed | U | [L][M] |
| ntwk/lan-wan-config, ntwk/dualwaninfo | R | yes | Ethernet WAN mode | U | [L] |
| staticroute/* | R | yes | newer devices | U | [L] |

## 6. Security
Field names marked U are from memory of the HiLink web UI. **GET first and echo back exactly the same structure.** A list POST normally replaces the whole list.

| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| security/firewall-switch | R/W | yes | FirewallMainSwitch, FirewallIPFilterSwitch, FirewallWanPortPingSwitch, firewallurlfilterswitch, firewallmacfilterswitch | S | [L] |
| security/lan-ip-filter | R/W | yes | LanIPFilters/LanIPFilter[]{LanIPFilter + LanStartAddress, LanEndAddress, LanStartPort, LanEndPort, WanStartAddress, WanEndAddress, WanStartPort, WanEndPort, Protocol, Status} | endpoint S, fields U | [L] |
| security/url-filter | R/W | yes | UrlFilters/UrlFilter[]{value} | endpoint S, fields U | [L] |
| security/white-lan-ip-filter, white-url-filter | R/(W) | yes | allow-list versions | U | [L] |
| security/mac-filter | R/(W) | yes | unknown | U | [L][M] |
| security/virtual-servers | R/W | yes | Servers/Server[]{VirtualServerIPName, VirtualServerStatus, VirtualServerRemoteIP, VirtualServerWanPort, VirtualServerWanEndPort, VirtualServerLanPort, VirtualServerLanEndPort, VirtualServerIPAddress, VirtualServerProtocol}; max 32 [H] | endpoint S, fields U | [L][H] |
| security/special-applications | R/(W) | yes | port triggering; fields unknown | U | [L] |
| security/dmz | R/W | yes | DmzStatus, DmzIPAddress | S | [L] |
| security/sip | R/W | yes | SipStatus, SipPort | S | [L] |
| security/upnp | R/W | yes | UpnpStatus | S | [L] |
| security/nat | R (W unknown) | yes | NAT type | U | [L] |
| security/bridgemode, feature-switch | R | yes | flags | S | [L] |
| ntwk/lan_upnp_portmapping | R | yes | active UPnP mappings | U | [L] |

## 7. SIM and PIN
| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| pin/status, pin/simlock, pin/save-pin | R | yes | SimState, PinOptState, SimPinTimes, SimPukTimes; SimLockEnable | S | [L] |
| pin/operate | W (encrypted in [L]) | yes | OperateType, CurrentPin, NewPin, PukCode | S | [L] |

## 8. SMS, phonebook, USSD
| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| sms/sms-count | R | yes | LocalUnread, LocalInbox, LocalOutbox, SimUsed… | S | [L] |
| sms/sms-list | POST-read | yes | PageIndex, ReadCount, BoxType (1 inbox, 2 sent, 3 draft), SortType, Ascending, UnreadPreferred | S, A | [L][M] |
| sms/set-read, delete-sms | W | yes | Index | S, A | [L][M] |
| sms/send-sms, save-sms | W | yes | Index=-1, Phones/Phone, Sca, Content, Length, Reserved (encoding), Date | S, A | [L][M] |
| sms/send-status, cancel-send | R / W | yes | progress | S | [L] |
| sms/config | R/W | yes | SaveMode, Validity, Sca, UseSReport, SendType, Priority | S | [L] |
| sms/backup-sim | W | yes | IsMove, Date | U | [L] |
| ussd/send, get, status | W / R | yes | content, codeType, timeout | S | [L] |
| pb/pb-list, pb-new, pb-delete, group-list | POST-read / W | yes | GroupID, PageIndex, ReadCount, SaveType, KeyWord; Field{Name, Value}; Index | S | [L] |

## 9. Statistics and data limit
| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| monitoring/traffic-statistics | R | yes | CurrentConnectTime, CurrentUpload/Download(Rate), TotalUpload/Download, TotalConnectTime | S | [L][D] |
| monitoring/month_statistics | R | yes | CurrentMonthDownload, CurrentMonthUpload, MonthDuration, MonthLastClearTime | S | [L] |
| monitoring/start_date | R/W | yes | StartDay, DataLimit, MonthThreshold, SetMonthData=1 | S | [L] |
| monitoring/clear-traffic | W | yes | ClearTraffic=1 (erases counters) | S | [L] |
| monitoring/daily-data-limit, start_date_wlan, month_statistics_wlan | R/(W) | yes | may be unsupported | U | [L] |

## 10. System and maintenance
| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| device/information | R | yes* | DeviceName, SerialNumber, Imei, Imsi, Iccid, HardwareVersion, SoftwareVersion, WebUIVersion, MacAddress1, WanIPAddress, workmode | B | [W][L] |
| device/basic_information, device-feature-switch | R | token (feature-switch) | model, flags | B | [W][L] |
| global/module-switch | R | token | sms_enabled, ussd_enabled, pb_enabled, localupdate_enabled… | B | [W] |
| device/control | W | yes | Control: **1 reboot, 2 factory reset, 3 backup config, 4 power off** | S | [L] |
| `/nvram.bak` (after Control=3) | R | yes | config backup; contains secrets | B | [W] |
| syslog/querylog | R | token | system log | B | [W] |
| diagnosis/diagnose_ping | R/W | yes | Host, Timeout | S | [L] |
| diagnosis/diagnose_traceroute, tracerouteresult | R/W | yes | Host, MaxHopCount, Timeout. [W] saw the POST accepted on B310 but the command failed | B (poor) | [L][W] |
| diagnosis/time_reboot | R (W unknown) | yes | built-in scheduled reboot, may not exist | U | [L] |
| user/logout, user/heartbeat | W / R | yes | Logout=1 | S | [L] |
| user/password | W | yes | password change; endpoint and fields not confirmed | U | [L] |
| language/current-language | R/W | yes | CurrentLanguage | S | [L] |
| sntp/settings, sntpswitch, timeinfo; time/timeout; timerule/timerule | R | yes | time settings | U | [L] |
| led/nightmode | R/(W) | yes | may be unsupported | U | [L] |
| online-update/status | R | token | update state | B | [W] |
| online-update/check-new-version, autoupdate-config | R/W | yes | auto_update, ui_download | S | [L] |
| online-update/configuration | R | yes* | | B | [W] |
| filemanager/upload | W | yes | local firmware upload. **Do not add** | B (page exists) | [W] |
| device/mode | W | yes | debug/telnet; returns 100002 on 21.333. **Do not add** | B | [W] |

## 11. Voice, VPN, DDNS and others
| Endpoint | RW | Login | Fields | Ev | Src |
|---|---|---|---|---|---|
| voice/featureswitch, sipaccount, sipserver, sipadvance, speeddial, codec, volte | R | yes | VoIP settings; unknown | U | [L] |
| ddns/ddns-list, status, serverlist | R/(W) | yes | fields unknown | U | [L][D] |
| vpn/status, l2tp_settings, pptp_settings, feature-switch | R/(W) | yes | enable… | U | [L] |
| cradle/status-info | R | token | Ethernet WAN status | B | [W] |

USB, SD card, Bluetooth, printer and vSIM endpoints in [L] do not apply: [W] found no USB socket on the B310s-22.

---

## Ideas from other router UIs
References: OpenWrt [SQM](https://openwrt.org/docs/guide-user/network/traffic-shaping/sqm), [LTE modem guide](https://openwrt.org/docs/guide-user/network/wan/wwan/ltedongle) (watchdog, scheduled reboot, modem status and SMS apps), [luci-app-statistics](https://openwrt.org/docs/guide-user/luci/luci_app_statistics), [YALA app feature list](https://f-droid.org/en/packages/com.nightcode.luci/).

| Feature | How here | Feasible |
|---|---|---|
| LTE band lock | net/net-mode | Yes (verify list) |
| Signal and ping history, antenna aiming with sound | poll device/signal, store on the PC | Yes |
| Connection watchdog (redial, then reboot) | PC pings out; dataswitch off/on; control=1 | Yes, only while the PC runs |
| Scheduled reboot, Wi-Fi schedule, night band preference | dashboard scheduler | Yes, only while the PC runs |
| Long-term usage history, forecast, cap alerts | month_statistics stored on the PC | Yes |
| Block a device | WLAN MAC filter; wired only through LAN IP filter | Partly |
| Guest Wi-Fi with QR code | multi-basic-settings; QR generated locally | Check that a guest SSID exists |
| Family DNS / ad-block DNS | dhcp/settings PrimaryDns, SecondaryDns | Yes; clients can bypass it |
| Ping / traceroute page | diagnosis/*, or run from the PC | Yes (PC version is more reliable) |
| Wake-on-LAN | sent by the dashboard PC, no router API | Yes |
| Speed test | runs on the PC | Yes; uses mobile data |
| Per-device usage, speed limits, SQM/QoS, VLAN, WireGuard, packet capture | no HiLink endpoint found | No |

## Prioritised build list
Lock-out flags: 🔴 can cut off your access or need a physical reset; 🟠 can cut internet or Wi-Fi but the admin page stays reachable by cable; 🟢 low risk.

**P1: high value**
1. 🟠 LTE band lock. Read net-mode-list, show only listed bands, keep the old values, and auto-revert if not connected after about 60 s. A band your tower lacks means no service. Safe only because you manage the router over LAN.
2. 🟢 Signal detail (RSRP, RSRQ, SINR, PCI, cell ID, band) with history and antenna-aim mode.
3. 🟢 SMS inbox, read, mark read, delete (delete is permanent). Sending is 🟠: it costs money.
4. 🟢 Reboot button with confirmation (brief outage).
5. 🟢 Connect/disconnect and mobile data switch (🟠), plus watchdog with a retry limit.
6. 🟢 All connected devices via lan/HostInfo; log viewer via syslog/querylog.

**P2**
7. 🟠 Wi-Fi MAC block. An allow list that omits your device disconnects it (🔴 if you have no cable).
8. 🟠 Guest Wi-Fi, WPS button (leave WPS off by default).
9. 🟢 Ping/traceroute; alerts for new SMS and data cap; usage history export.
10. 🟠 DNS override; USSD (some codes charge money).
11. 🟢 SIP ALG toggle; LAN IP and URL filters after a GET confirms the fields (🟠; a wrong IP filter can block all clients).
12. 🟠 Manual network selection. Always offer "back to automatic".

**P3, add only with strong guards**
13. 🔴 LAN IP, netmask or DHCP disable (dhcp/settings): you may lose the router's address.
14. 🔴 SIM PIN (pin/operate): wrong attempts lead to PUK and a dead SIM. Never retry automatically.
15. 🔴 Admin password change and login retries: repeated failures lock login (108007). Never loop on a failed password.
16. 🔴 Wi-Fi SSID, password, security mode or radio off: locks out wireless-only clients.
17. 🔴 Factory reset (Control=2) and power off (Control=4). Power off needs someone at the router. Better left out.
18. 🟢 to write, sensitive to keep: config backup (Control=3, /nvram.bak holds passwords). Do not build restore.

**Leave out**: firmware upload or update, device/mode, ntwk/celllock writes, antenna writes until the fields are confirmed.

## Security note
[W] reports that on 21.333 `syslog/querylog`, `monitoring/status` and some other reads need only a session token, not a password. Anyone on your LAN or Wi-Fi may be able to read them. Keep the Wi-Fi password strong, and do not expose the dashboard or router to the WAN (no DMZ or port forward to them).

## Not verified / open
- Nothing was tested on a B310s-927.
- No B310 emulator or full-menu screenshot set was found, so the section list is assembled from the sources above.
- Fields marked U (especially filter, virtual server, special application, DDNS, voice, static lease) need a logged-in GET, or a read of the web UI JavaScript for your firmware, before any write.

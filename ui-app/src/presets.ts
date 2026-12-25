// APN presets for Sri Lankan providers.
// source: "official" = read from the provider's own site; "community" = third-party APN list, double-check with your provider.
export type Preset = {
  id: string
  name: string
  profile: string
  apn: string
  mccmnc: string
  auth: 'none' | 'pap' | 'chap'
  source: 'official' | 'community'
  note?: string
}

// Dialog and Airtel codes are unverified: they match a third-party MCC-MNC list only,
// not an operator source or a real SIM.
const DIALOG = '41302'
const AIRTEL = '41305'

export const CARRIERS: Record<string, string> = { '41301': 'Mobitel', [DIALOG]: 'Dialog', [AIRTEL]: 'Airtel', '41308': 'Hutch' }

export const PRESETS: Preset[] = [
  { id: 'dialog-post', name: 'Dialog (postpaid / broadband)', profile: 'Dialog', apn: 'dialogbb', mccmnc: DIALOG, auth: 'none', source: 'official',
    note: 'From dialog.lk APN page.' },
  { id: 'dialog-pre', name: 'Dialog (prepaid)', profile: 'Dialog', apn: 'ppwap', mccmnc: DIALOG, auth: 'none', source: 'official',
    note: 'From dialog.lk APN page.' },
  { id: 'airtel', name: 'Airtel', profile: 'airtellive', apn: 'airtelive', mccmnc: AIRTEL, auth: 'none', source: 'official',
    note: 'From airtel.lk support page. Airtel and Dialog have merged; your SIM may now use Dialog settings.' },
  { id: 'mobitel', name: 'Mobitel', profile: 'Mobitel', apn: 'default', mccmnc: '41301', auth: 'none', source: 'community',
    note: 'Community list says "default". Confirm with Mobitel.' },
  { id: 'hutch', name: 'Hutch', profile: 'Hutch', apn: 'default', mccmnc: '41308', auth: 'none', source: 'community',
    note: 'Community list says "default". Confirm with Hutch.' },
]

export interface CategoryGradeStyle {
  key: string;
  label: string;
  shortLabel: string;
  badgeClass: string;
  dotClass: string;
  borderLeftClass: string;
  tintBgClass: string;
}

export interface SeverityGradeStyle {
  key: string;
  label: string;
  badgeClass: string;
  dotClass: string;
  borderLeftClass: string;
  cardBgClass: string;
}

export const CATEGORY_GRADES: Record<string, CategoryGradeStyle> = {
  whatsapp: {
    key: 'whatsapp',
    label: 'WhatsApp Chat',
    shortLabel: 'WhatsApp',
    badgeClass: 'border-[#B5DFCA] bg-[#ECF8F1] text-[#15623E]',
    dotClass: 'bg-[#15623E]',
    borderLeftClass: 'border-l-[#15623E]',
    tintBgClass: 'bg-[#F4FBF7]',
  },
  sms: {
    key: 'sms',
    label: 'SMS History',
    shortLabel: 'SMS',
    badgeClass: 'border-[#D3C4E8] bg-[#F5F1FA] text-[#5B3B8C]',
    dotClass: 'bg-[#5B3B8C]',
    borderLeftClass: 'border-l-[#5B3B8C]',
    tintBgClass: 'bg-[#FAF7FD]',
  },
  email: {
    key: 'email',
    label: 'Email History',
    shortLabel: 'Email',
    badgeClass: 'border-[#BFCFE8] bg-[#EFF4FB] text-[#1D4678]',
    dotClass: 'bg-[#1D4678]',
    borderLeftClass: 'border-l-[#1D4678]',
    tintBgClass: 'bg-[#F6F9FD]',
  },
  auth_vpn: {
    key: 'auth_vpn',
    label: 'VPN Auth Log',
    shortLabel: 'VPN Auth',
    badgeClass: 'border-[#E6C79C] bg-[#FDF5E8] text-[#9A5906]',
    dotClass: 'bg-[#9A5906]',
    borderLeftClass: 'border-l-[#9A5906]',
    tintBgClass: 'bg-[#FEFBF4]',
  },
  endpoint_ad: {
    key: 'endpoint_ad',
    label: 'Active Directory',
    shortLabel: 'AD Log',
    badgeClass: 'border-[#B8D7DA] bg-[#EFF7F8] text-[#0F5C66]',
    dotClass: 'bg-[#0F5C66]',
    borderLeftClass: 'border-l-[#0F5C66]',
    tintBgClass: 'bg-[#F5FAFA]',
  },
  network_firewall: {
    key: 'network_firewall',
    label: 'Firewall Log',
    shortLabel: 'Firewall',
    badgeClass: 'border-[#C7D2DE] bg-[#F2F5F8] text-[#334E68]',
    dotClass: 'bg-[#334E68]',
    borderLeftClass: 'border-l-[#334E68]',
    tintBgClass: 'bg-[#F8FAFC]',
  },
  cloud_storage: {
    key: 'cloud_storage',
    label: 'Cloud Audit',
    shortLabel: 'Cloud',
    badgeClass: 'border-[#E5C1B5] bg-[#FDF2EE] text-[#8F3A1E]',
    dotClass: 'bg-[#8F3A1E]',
    borderLeftClass: 'border-l-[#8F3A1E]',
    tintBgClass: 'bg-[#FEF8F5]',
  },
  financial: {
    key: 'financial',
    label: 'Financial / UPI',
    shortLabel: 'Financial',
    badgeClass: 'border-[#C7D2FE] bg-[#EEF2FF] text-[#4338CA]',
    dotClass: 'bg-[#4338CA]',
    borderLeftClass: 'border-l-[#4338CA]',
    tintBgClass: 'bg-[#F8FAFF]',
  },
  web_access: {
    key: 'web_access',
    label: 'Web Access Log',
    shortLabel: 'Web Log',
    badgeClass: 'border-[#BBD5E5] bg-[#EFF6FA] text-[#1A5276]',
    dotClass: 'bg-[#1A5276]',
    borderLeftClass: 'border-l-[#1A5276]',
    tintBgClass: 'bg-[#F6FAFD]',
  },
  device_triage: {
    key: 'device_triage',
    label: 'Device Triage',
    shortLabel: 'Device',
    badgeClass: 'border-[#D5CFC2] bg-[#F5F3EE] text-[#4E4A42]',
    dotClass: 'bg-[#4E4A42]',
    borderLeftClass: 'border-l-[#4E4A42]',
    tintBgClass: 'bg-[#FAF9F6]',
  },
  system_log: {
    key: 'system_log',
    label: 'Chat / System Log',
    shortLabel: 'System/Chat',
    badgeClass: 'border-[#D9D6CD] bg-[#F4F2EC] text-[#525960]',
    dotClass: 'bg-[#525960]',
    borderLeftClass: 'border-l-[#525960]',
    tintBgClass: 'bg-[#FAF9F6]',
  },
};

export const SEVERITY_GRADES: Record<string, SeverityGradeStyle> = {
  critical: {
    key: 'critical',
    label: 'Critical',
    badgeClass: 'border-[#E5B5B5] bg-[#FDF1F1] text-[#9F2D2D]',
    dotClass: 'bg-[#9F2D2D]',
    borderLeftClass: 'border-l-[#9F2D2D]',
    cardBgClass: 'bg-[#FFFDFD]',
  },
  high: {
    key: 'high',
    label: 'High',
    badgeClass: 'border-[#E7CFA6] bg-[#FEF7EA] text-[#A86408]',
    dotClass: 'bg-[#A86408]',
    borderLeftClass: 'border-l-[#A86408]',
    cardBgClass: 'bg-[#FFFEFB]',
  },
  medium: {
    key: 'medium',
    label: 'Medium',
    badgeClass: 'border-[#C5D6E8] bg-[#F1F6FB] text-[#1E4E79]',
    dotClass: 'bg-[#1E4E79]',
    borderLeftClass: 'border-l-[#1E4E79]',
    cardBgClass: 'bg-white',
  },
  low: {
    key: 'low',
    label: 'Low',
    badgeClass: 'border-[#B8D7DA] bg-[#EFF7F8] text-[#0F5C66]',
    dotClass: 'bg-[#0F5C66]',
    borderLeftClass: 'border-l-[#0F5C66]',
    cardBgClass: 'bg-white',
  },
  info: {
    key: 'info',
    label: 'Normal / Info',
    badgeClass: 'border-[#DDD9CE] bg-[#F4F2EC] text-[#525960]',
    dotClass: 'bg-[#767D85]',
    borderLeftClass: 'border-l-[#CFCAC0]',
    cardBgClass: 'bg-white',
  },
};

export function getCategoryStyle(category: string | undefined): CategoryGradeStyle {
  return CATEGORY_GRADES[category ?? 'system_log'] ?? CATEGORY_GRADES.system_log;
}

export function getSeverityStyle(severity: string | undefined): SeverityGradeStyle {
  const norm = (severity ?? 'info').toLowerCase();
  return SEVERITY_GRADES[norm] ?? SEVERITY_GRADES.info;
}

export interface TimelinePresetDefinition {
  id: string;
  label: string;
  description: string;
}

export const TIMELINE_PRESETS: TimelinePresetDefinition[] = [
  { id: 'all', label: 'All Events', description: 'Complete chronological log' },
  {
    id: 'suspicious-all',
    label: 'Flagged Suspicious',
    description: 'High/Critical events & rule hits',
  },
  {
    id: 'whatsapp-flagged',
    label: 'WhatsApp Flagged',
    description: 'Flagged WhatsApp messages',
  },
  {
    id: 'whatsapp-all',
    label: 'All WhatsApp',
    description: 'Complete WhatsApp export history',
  },
  {
    id: 'sms-all',
    label: 'SMS History',
    description: 'SMS messages & bank alerts',
  },
  {
    id: 'email-all',
    label: 'Email History',
    description: 'Emails, headers & phishing delivery',
  },
  {
    id: 'auth-and-network',
    label: 'Auth, AD & Firewall',
    description: 'VPN, Active Directory & perimeter logs',
  },
  {
    id: 'financial-and-exfil',
    label: 'Financial & Cloud Exfil',
    description: 'UPI transfers & cloud downloads',
  },
  {
    id: 'clock-corrected',
    label: 'Clock-Corrected Only',
    description: 'Events adjusted for source drift',
  },
];

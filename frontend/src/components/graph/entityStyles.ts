import {
  ArrowLeftRight,
  Cpu,
  FileArchive,
  Globe,
  KeyRound,
  Landmark,
  Link2,
  Mail,
  Phone,
  ShieldAlert,
  User,
} from 'lucide-react';

export interface EntityTypeStyle {
  border: string;
  bg: string;
  badgeBg: string;
  badgeText: string;
  typeLabel: string;
  Icon: typeof Globe;
}

export const ENTITY_NODE_STYLES: Record<string, EntityTypeStyle> = {
  suspect_id: {
    border: 'border-[#9F2D2D]',
    bg: 'bg-[#FDF5F5]',
    badgeBg: 'bg-[#FBE4E4]',
    badgeText: 'text-[#9F2D2D]',
    typeLabel: 'Suspect Profile',
    Icon: ShieldAlert,
  },
  employee_id: {
    border: 'border-[#0F5C66]',
    bg: 'bg-[#EFF7F8]',
    badgeBg: 'bg-[#DCEEEF]',
    badgeText: 'text-[#0F5C66]',
    typeLabel: 'Employee ID',
    Icon: User,
  },
  ip: {
    border: 'border-[#1E4E79]',
    bg: 'bg-[#F3F7FB]',
    badgeBg: 'bg-[#E1EBF4]',
    badgeText: 'text-[#1E4E79]',
    typeLabel: 'IP Address',
    Icon: Globe,
  },
  mac: {
    border: 'border-[#475569]',
    bg: 'bg-[#F5F7F9]',
    badgeBg: 'bg-[#E5E9EE]',
    badgeText: 'text-[#334155]',
    typeLabel: 'Device / MAC',
    Icon: Cpu,
  },
  email: {
    border: 'border-[#3B5998]',
    bg: 'bg-[#F4F6FB]',
    badgeBg: 'bg-[#E2E8F5]',
    badgeText: 'text-[#2D4373]',
    typeLabel: 'Email',
    Icon: Mail,
  },
  transaction_id: {
    border: 'border-[#A86408]',
    bg: 'bg-[#FEF9EE]',
    badgeBg: 'bg-[#FBECC8]',
    badgeText: 'text-[#8F5404]',
    typeLabel: 'Transaction',
    Icon: ArrowLeftRight,
  },
  account: {
    border: 'border-[#1B653E]',
    bg: 'bg-[#F2F9F5]',
    badgeBg: 'bg-[#DDF0E5]',
    badgeText: 'text-[#1B653E]',
    typeLabel: 'Bank Account',
    Icon: Landmark,
  },
  filename: {
    border: 'border-[#8C5319]',
    bg: 'bg-[#FCF6EF]',
    badgeBg: 'bg-[#F5E4D0]',
    badgeText: 'text-[#784410]',
    typeLabel: 'Cloud / Artifact File',
    Icon: FileArchive,
  },
  phone: {
    border: 'border-[#6B4C7A]',
    bg: 'bg-[#F8F5FA]',
    badgeBg: 'bg-[#ECE3F0]',
    badgeText: 'text-[#5A3D68]',
    typeLabel: 'External Contact',
    Icon: Phone,
  },
  url: {
    border: 'border-[#5B6068]',
    bg: 'bg-[#F6F5F1]',
    badgeBg: 'bg-[#E7E4DC]',
    badgeText: 'text-[#42474E]',
    typeLabel: 'URL',
    Icon: Link2,
  },
  api_token: {
    border: 'border-[#B45309]',
    bg: 'bg-[#FFF8EC]',
    badgeBg: 'bg-[#FDE6C4]',
    badgeText: 'text-[#92400E]',
    typeLabel: 'API Token',
    Icon: KeyRound,
  },
  upi_id: {
    border: 'border-[#0F5C66]',
    bg: 'bg-[#EFF7F8]',
    badgeBg: 'bg-[#DCEEEF]',
    badgeText: 'text-[#0B4A52]',
    typeLabel: 'UPI Handle',
    Icon: Landmark,
  },
  domain: {
    border: 'border-[#1E4E79]',
    bg: 'bg-[#F2F6FA]',
    badgeBg: 'bg-[#DDE8F3]',
    badgeText: 'text-[#1E4E79]',
    typeLabel: 'Domain',
    Icon: Globe,
  },
  device_id: {
    border: 'border-[#475569]',
    bg: 'bg-[#F5F7F9]',
    badgeBg: 'bg-[#E5E9EE]',
    badgeText: 'text-[#334155]',
    typeLabel: 'Device ID',
    Icon: Cpu,
  },
  username: {
    border: 'border-[#6B4C7A]',
    bg: 'bg-[#F8F5FA]',
    badgeBg: 'bg-[#ECE3F0]',
    badgeText: 'text-[#5A3D68]',
    typeLabel: 'Social Handle',
    Icon: User,
  },
  profile_url: {
    border: 'border-[#3B5998]',
    bg: 'bg-[#F4F6FB]',
    badgeBg: 'bg-[#E2E8F5]',
    badgeText: 'text-[#2D4373]',
    typeLabel: 'Social Profile',
    Icon: Link2,
  },
};

// Parsing ends in Needs review or Failed; confirming a parse that needs review makes it Confirmed.
export const PARSE_STATUSES = ['Processing', 'Needs review', 'Confirmed', 'Failed'] as const;

export type ParseStatus = (typeof PARSE_STATUSES)[number];

export const RESUME_VERSION_LIMIT = 10;

// Parsing the same file more often than this rarely helps, so Retry is no longer offered.
export const MAX_PARSE_ATTEMPTS = 3;

// The sections parsing sorts a resume into, in the order the review screen shows them. Same names
// as SectionType in the backend's resumes/domain.py.
export const SECTION_TYPES = [
  'Contact',
  'Summary',
  'Education',
  'Experience',
  'Skills',
  'Projects',
] as const;

export type SectionType = (typeof SECTION_TYPES)[number];

// The text read under each heading. Empty for a section parsing did not find.
export type ParsedSections = Record<SectionType, string>;

export type ResumeVersion = {
  id: string;
  versionName: string;
  parseStatus: ParseStatus;
  isPrimary: boolean;
  uploaded: string; // YYYY-MM-DD
  fileType: string; // 'pdf' or 'docx'
  parseAttempts: number; // parses tried on the current file, counting the first
  failureReason: string; // empty unless parseStatus is Failed
  sections: ParsedSections;
  skills: string[]; // listed from the Skills section
};

export function emptySections(): ParsedSections {
  return { Contact: '', Summary: '', Education: '', Experience: '', Skills: '', Projects: '' };
}

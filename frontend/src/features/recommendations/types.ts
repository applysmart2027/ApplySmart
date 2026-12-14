export type Recommendation = {
  id: string;
  title: string;
  company: string;
  location: string;
  workType: string;
  experienceLevel: string;
  industry: string;
  description: string;
  responsibilities: string[];
  companyAbout: string;
};

export type RecommendationPreferences = {
  jobTypes: string[];
  locations: string[];
  industries: string[];
  experienceLevels: string[];
};

export type Reminder = {
  id: string;
  title: string;
  relatedJob: string;
  dueDate: string;
  completed: boolean;
};

export interface UpcomingDeadline {
  applicationId: number;
  jobTitle: string;
  employer: string;
  deadline: string;
}

export interface ProgressSummary {
  countsByStage: Record<string, number>;
  responseRate: number;
  upcomingDeadlines: UpcomingDeadline[];
}
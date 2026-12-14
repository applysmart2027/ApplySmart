import { useEffect, useState  } from 'react';
import { Link } from 'react-router';
import { sampleRecommendations } from './sampleData';
import './recommendations.css';
import type { RecommendationPreferences, Recommendation } from './types';
import { getPreferences } from './api';

export function RecommendationsPage() {
  const [search, setSearch] = useState('');
  const [preferences, setPreferences] =useState<RecommendationPreferences | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => { getPreferences().then((data) => {
    setPreferences(data);
  }).catch(() => {
    setError(true);
  }); }, []);

  const searchText = search.trim().toLowerCase();

  function getFitScore(job: Recommendation) {
    if (!preferences) return 0;
    let score = 0;

    if (preferences.jobTypes.includes(job.workType)) {
      score++;
    }
    if (
      preferences.locations.some((location) =>
        job.location.toLowerCase().includes(location.trim().toLowerCase()),
      )
    ){
      score++;
    }
    if (
      preferences.industries.some(
        (industry) =>
          job.industry.toLowerCase() === industry.trim().toLowerCase(),
      )
    ) {
      score++;
    }
    if (preferences.experienceLevels.includes(job.experienceLevel)) {
      score++;
    }
    return score;
  }

  const hasPreferences =
    preferences !== null &&
    (
      preferences.jobTypes.length > 0 ||
      preferences.locations.length > 0 ||
      preferences.industries.length > 0 ||
      preferences.experienceLevels.length > 0
    );

  const filteredRecommendations = sampleRecommendations.filter((job) => {
    if (!preferences) return false;
    const matchesSearch = [
      job.title,
      job.company,
      job.location,
      job.industry,
      job.workType,
      job.experienceLevel,
    ].some((value) => value.toLowerCase().includes(searchText));

    return (
      matchesSearch && (!hasPreferences || getFitScore(job) > 0)
    );
  }).sort((a, b) => getFitScore(b) - getFitScore(a));
  
  return (
    <section className="recommendations-page">
      <div className="recommendations-top-nav">
        <Link
          className="recommendations-tab active"
          to="/recommendations">
          Recommended Jobs</Link>

        <Link
          className="recommendations-tab"
          to="/recommendations/summary"
        >
          Progress Summary
        </Link>

        <Link
          className="recommendations-tab"
          to="/recommendations/reminders"
        >
          Reminders & Follow-ups
        </Link>
      </div>

      <div className="page-header">
        <div>
          <h1>Recommended Jobs</h1>
          <p className="page-intro">
            Job recommendations based on your profile and preferences.
          </p>
        </div>

        <div className="page-header-actions">
          <Link
            className="button button-primary"
            to="/recommendations/preferences"
          >
            Edit Preferences
          </Link>
        </div>
      </div>

      <div className="recommendations-search">
        <label className="field">
          Search jobs
          <input
            type="search"
            placeholder="Search job title or keyword"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
      </div>

      <div className="recommendation-list"> 
        {error ? (
          <p role="alert">
          Failed to load recommendation preferences.
          </p>
        ) : !preferences ? (
            <p role="status">Loading recommendations...</p>
        ) : filteredRecommendations.length === 0 ? (
          <div className="empty-state panel">
            <h2>No recommended jobs found</h2>
            <p>
              Try changing your search or recommendation preferences.
            </p>
          </div>
        ) : (
          filteredRecommendations.map((job) => (
            <article
              className="recommendation-card panel"
              key={job.id}
            >
              <div className="recommendation-logo">
                {job.company.charAt(0)}
              </div>

              <div className="recommendation-content">
                <h2>{job.title}</h2>

                <p className="recommendation-company">
                  {job.company}
                </p>

                <p className="recommendation-location">
                  <img className="location-icon" src="/geo-alt-fill.svg" alt="" aria-hidden="true"/>
                  {job.location}
                </p>

                <div className="recommendation-tags">
                  <span>{job.workType}</span>
                  <span>{job.experienceLevel}</span>
                  <span>{job.industry}</span>
                </div>
              </div>

              <Link
                className="button"
                to={`/recommendations/job/${job.id}`}
              >
                View Details
              </Link>
            </article>
          ))
        )}
      </div>
    </section>
  );
}
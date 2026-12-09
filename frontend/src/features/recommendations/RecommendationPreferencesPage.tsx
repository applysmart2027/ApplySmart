import { Link } from 'react-router';
import {useEffect, useState} from 'react';
import {getPreferences, savePreferences} from './api';
import './recommendations.css';

export function RecommendationPreferencesPage() {
  const [jobTypes, setJobTypes] = useState<string[]>([]);
  const [locations, setLocations] = useState('');
  const [industries, setIndustries] = useState('');
  const [experienceLevels, setExperienceLevels] = useState<string[]>([]);
  const [message, setMessage] = useState('');

  useEffect(() => {
    async function loadPreferences() {
      try{
        const preferences = await getPreferences();
        setJobTypes(preferences.jobTypes);
        setLocations(preferences.locations.join(', '));
        setIndustries(preferences.industries.join(', '));
        setExperienceLevels(preferences.experienceLevels);
      } catch{
        setMessage('Failed to load preferences. Please try again later.');
      }
    }
    loadPreferences();
  }, []);

  function toggleValue(
    value: string,
    values: string[],
    setValues: (values: string[]) => void,
  ) {
    if (values.includes(value)) {
      setValues(values.filter((item) => item !== value));
    } else {
      setValues([...values, value]);
    }
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try{
      await savePreferences({
        jobTypes,
        locations: locations.split(',').map((value) => value.trim()).filter(Boolean),
        industries: industries.split(',').map((value) => value.trim()).filter(Boolean),
        experienceLevels,
      });
      setMessage('Preferences saved!');
    } catch {
      setMessage('Failed to save preferences. Please try again later.');
    }
  }


  return (
    <section className="recommendations-page">
      <div className="secondary-page-header">
        <Link className="text-link" to="/recommendations">
          Back to Recommended Jobs
        </Link>

        <h1>Recommendation Preferences</h1>

        <p className="page-intro">Set your preferences to get recommendations tailored to you.</p>
      </div>

      <form
        className="preferences-form panel"
        onSubmit={handleSubmit}
      >
        <fieldset className="preferences-group">
          <legend>Job Types</legend>

          <label>
            <input
              type="checkbox"
              checked={jobTypes.includes('Full Time')}
              onChange={() => toggleValue('Full Time', jobTypes, setJobTypes)}
            />
            Full Time
          </label>

          <label>
            <input
              type="checkbox"
              checked={jobTypes.includes('Co-op')}
              onChange={() => toggleValue('Co-op', jobTypes, setJobTypes)}  
            />
            Co-op
          </label>

          <label>
            <input
              type="checkbox"
              checked={ jobTypes.includes('Internship')}
              onChange={() => toggleValue('Internship', jobTypes, setJobTypes)}
            />
            Internship
          </label>

          <label>
            <input
              type="checkbox"
              checked={jobTypes.includes('Part-Time')}
              onChange={() => toggleValue('Part-Time', jobTypes, setJobTypes)}
            />
            Part-Time
          </label>

          <label>
            <input
              type="checkbox"
              checked={jobTypes.includes('Contract')}
              onChange={() => toggleValue('Contract', jobTypes, setJobTypes)}
            />
            Contract
          </label>

          <label>
            <input
              type="checkbox"
              checked={jobTypes.includes('Remote')}
              onChange={() => toggleValue('Remote', jobTypes, setJobTypes)}
            />  
            Remote
          </label>
        </fieldset>

        <div className="field">
          <label htmlFor="locations">Locations</label>

          <input
            id="locations"
            type="text"
            value = {locations}
            onChange={(event) => setLocations(event.target.value)} 
          />
        </div>

        <div className="field">
          <label htmlFor="industries">Industries</label>

          <input
            id="industries"
            type="text"
            value = {industries}
            onChange={(event) => setIndustries(event.target.value)} 
          />
        </div>

        <fieldset className="preferences-group">
          <legend>Experience Level</legend>

          <label>
            <input
              type="checkbox"
              checked={experienceLevels.includes('Entry Level')}
              onChange={() => toggleValue('Entry Level', experienceLevels, setExperienceLevels)}
            />
            Entry Level
          </label>

          <label>
            <input
              type="checkbox"
              checked={experienceLevels.includes('Junior')}
              onChange={() => toggleValue('Junior', experienceLevels, setExperienceLevels)}
            />
            Junior
          </label>

          <label>
            <input
              type="checkbox"
              checked={experienceLevels.includes('Senior')}
              onChange={() => toggleValue('Senior', experienceLevels, setExperienceLevels)}
            />
            Senior
          </label>
        </fieldset>

        {message && <p className="message">{message}</p>}

        <div className="preferences-actions">
          <Link className="button" to="/recommendations">
            Cancel
          </Link>

          <button className="button button-primary" type="submit">
            Save
          </button>
        </div>
      </form>
    </section>
  );
}
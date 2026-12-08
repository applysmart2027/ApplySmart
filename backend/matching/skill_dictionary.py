"""Canonical qualifications with explicit aliases for the elaboration release."""

import re

# Canonical IDs are used in stored results and evaluation labels. Keep aliases specific enough
# that a mention normally refers to the same skill, even outside a list of requirements.
_SKILLS = (
    ('aws', 'AWS', ('Amazon Web Services',)),
    ('azure', 'Microsoft Azure', ('Azure',)),
    ('gcp', 'Google Cloud', ('Google Cloud Platform', 'GCP')),
    ('aws-lambda', 'AWS Lambda', ('Amazon Lambda',)),
    ('ec2', 'Amazon EC2', ('EC2',)),
    ('s3', 'Amazon S3', ('AWS S3',)),
    ('cloudformation', 'AWS CloudFormation', ('CloudFormation',)),
    ('docker', 'Docker', ()),
    ('kubernetes', 'Kubernetes', ('K8s',)),
    ('terraform', 'Terraform', ()),
    ('ansible', 'Ansible', ()),
    ('jenkins', 'Jenkins', ()),
    ('ci-cd', 'CI/CD', ('CI-CD', 'continuous integration and continuous delivery',
                       'continuous integration and delivery', 'continuous integration and deployment')),
    ('linux', 'Linux', ('GNU/Linux',)),
    ('bash', 'Bash', ('Bourne Again Shell',)),
    ('powershell', 'PowerShell', ()),
    ('git', 'Git', ('Git version control',)),
    ('github', 'GitHub', ()),
    ('github-actions', 'GitHub Actions', ()),
    ('python', 'Python', ('Python3',)),
    ('java', 'Java', ()),
    ('javascript', 'JavaScript', ('ECMAScript',)),
    ('typescript', 'TypeScript', ()),
    ('cpp', 'C++', ('C plus plus',)),
    ('csharp', 'C#', ('C sharp', 'C-Sharp')),
    ('dotnet', '.NET', ('dotnet', '.NET Core', 'ASP.NET', 'ASP.NET Core', '.NET Framework')),
    ('ruby', 'Ruby', ('Ruby on Rails',)),
    ('kotlin', 'Kotlin', ()),
    ('php', 'PHP', ()),
    ('nodejs', 'Node.js', ('NodeJS', 'Node JS')),
    ('django', 'Django', ()),
    ('flask', 'Flask', ('Flask framework',)),
    ('angular', 'Angular', ('AngularJS',)),
    ('vue', 'Vue.js', ('VueJS', 'Vue JS')),
    ('html', 'HTML', ('HTML5',)),
    ('css', 'CSS', ('CSS3',)),
    ('rest', 'REST APIs', ('REST API', 'RESTful API', 'RESTful APIs', 'RESTful web services')),
    ('graphql', 'GraphQL', ()),
    ('sql', 'SQL', ('Structured Query Language',)),
    ('postgresql', 'PostgreSQL', ('Postgres',)),
    ('mysql', 'MySQL', ()),
    ('mongodb', 'MongoDB', ()),
    ('redis', 'Redis', ()),
    ('pandas', 'pandas', ('Python pandas',)),
    ('numpy', 'NumPy', ()),
    ('scikit-learn', 'scikit-learn', ('sklearn', 'scikit learn')),
    ('machine-learning', 'Machine learning', ()),
    ('power-bi', 'Power BI', ('PowerBI',)),
    ('tableau', 'Tableau', ()),
    ('etl', 'ETL', ('extract, transform, load', 'extract transform load')),
    ('data-visualization', 'Data visualization', ('data visualisation',)),
    ('data-analysis', 'Data analysis', ('analyzing data', 'analysing data')),
    ('statistical-analysis', 'Statistical analysis', ('statistical modelling', 'statistical modeling')),
    ('tcp-ip', 'TCP/IP', ('TCP-IP', 'TCP and IP')),
    ('dns', 'DNS', ('Domain Name System',)),
    ('dhcp', 'DHCP', ('Dynamic Host Configuration Protocol',)),
    ('vpn', 'VPN', ('VPNs', 'virtual private network', 'virtual private networks')),
    ('network-troubleshooting', 'Network troubleshooting', ('troubleshooting network issues',)),
    ('firewalls', 'Firewalls', ('firewall',)),
    ('wireshark', 'Wireshark', ()),
    ('cisco', 'Cisco', ('Cisco IOS',)),
    ('ccna', 'CCNA', ('Cisco Certified Network Associate',)),
    ('siem', 'SIEM', ('Security Information and Event Management',)),
    ('incident-response', 'Incident response', ('security incident handling',)),
    ('vulnerability-management', 'Vulnerability management', ('vulnerability scanning',)),
    ('iam', 'Identity and access management', ('IAM', 'identity & access management')),
    ('security-plus', 'CompTIA Security+', ('Security+', 'CompTIA Security Plus')),
    ('agile', 'Agile', ('Agile development', 'Agile methodologies')),
    ('scrum', 'Scrum', ()),
    ('jira', 'Jira', ()),
    ('unit-testing', 'Unit testing', ('unit tests',)),
    ('accessibility', 'Accessibility', ('WCAG', 'web accessibility')),
    ('communication', 'Communication skills', ('written communication', 'verbal communication',
                                                'oral communication', 'communicate clearly')),
    ('teamwork', 'Teamwork', ('team work', 'team collaboration', 'collaborate with team members')),
    ('customer-service', 'Customer service', ('customer support', 'client support')),
    ('problem-solving', 'Problem solving', ('problem-solving', 'solve problems')),
    ('time-management', 'Time management', ('manage time effectively',)),
    ('technical-writing', 'Technical writing', ('technical documentation',)),
    ('project-management', 'Project management', ('managing projects',)),
    ('bachelors-degree', "Bachelor's degree", ('Bachelor’s degree', 'Bachelor degree',
                                              'baccalaureate degree')),
    ('college-diploma', 'College diploma', ('post-secondary diploma', 'postsecondary diploma')),
    ('drivers-license', "Driver's license", ('driver’s license', "driver's licence", 'driver’s licence',
                                            'driving licence', 'driving license')),
    ('bilingual', 'Bilingual', ('fluency in both English and French',)),
    ('first-aid', 'First aid', ('first-aid',)),
)

# Standalone words like 'go', 'react', and 'excel' need distinguishing context.
# Keep the actual term as the matched span where possible so negation checks still apply.
_CONTEXTUAL_SKILLS = (
    ('go', 'Go', r'Golang|Go(?= (?:programming|developer|development|services|code)\b)'
                 r'|(?<=in )(?-i:Go)|(?<=using )(?-i:Go)|(?<=with )(?-i:Go)'),
    ('r', 'R', r'RStudio|R(?= (?:programming|language)\b)'
               r'|(?<=in )(?-i:R)|(?<=using )(?-i:R)|(?<=with )(?-i:R)'),
    ('c', 'C', r'C(?= (?:programming|language)\b)|(?<=in )(?-i:C)|(?<=using )(?-i:C)'),
    ('react', 'React', r'React\.js|ReactJS|React(?= (?:components|hooks|framework|library|experience)\b)'
                       r'|(?<=in )(?-i:React)|(?<=using )(?-i:React)|(?<=with )(?-i:React)'
                       r'|(?-i:React)(?=$|[.,;/:)]| and | or )'),
    ('excel', 'Microsoft Excel', r'Microsoft Excel|MS Excel|Excel(?= (?:spreadsheets|workbooks|skills)\b)'
                                 r'|(?<=using )(?-i:Excel)|(?<=with )(?-i:Excel)'
                                 r'|(?-i:Excel)(?=$|[.,;/:)]| and | or )'),
    ('swift', 'Swift', r'SwiftUI|Swift(?= (?:programming|developer|development|code)\b)'
                       r'|(?<=in )(?-i:Swift)|(?<=using )(?-i:Swift)|(?<=with )(?-i:Swift)'),
)


def _bounded(pattern):
    return re.compile(rf'(?<![\w+#.])(?:{pattern})(?![\w+#]|\.\w)', re.IGNORECASE)


SKILL_PATTERNS = tuple(
    (skill_id, title, _bounded('|'.join(map(re.escape, sorted((title, *aliases), key=len, reverse=True)))))
    for skill_id, title, aliases in _SKILLS
) + tuple(
    (skill_id, title, _bounded(pattern)) for skill_id, title, pattern in _CONTEXTUAL_SKILLS
)

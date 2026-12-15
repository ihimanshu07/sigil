"""GraphQL documents.

Split into a *core* query that must succeed and an *extras* query that is
best-effort. Some fields (sponsors, discussions) depend on schema previews or
token scopes; if they fail we still want a card, so they live apart and their
absence degrades the CHA sub-metrics rather than the whole scout.
"""

from __future__ import annotations

# Fetched for every scout. A failure here is a real failure.
CORE_PROFILE_QUERY = """
query SigilCore($login: String!, $from: DateTime!, $to: DateTime!) {
  rateLimit { limit cost remaining resetAt }
  user(login: $login) {
    __typename
    databaseId
    login
    name
    bio
    avatarUrl(size: 460)
    company
    location
    websiteUrl
    twitterUsername
    createdAt
    isHireable
    followers { totalCount }
    following { totalCount }
    gists(privacy: PUBLIC) { totalCount }
    repositories(privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) { totalCount }
    repositoriesContributedTo(
      first: 1
      includeUserRepositories: false
      contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY, PULL_REQUEST_REVIEW]
    ) { totalCount }

    contributionsCollection(from: $from, to: $to) {
      startedAt
      endedAt
      totalCommitContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalIssueContributions
      totalRepositoryContributions
      restrictedContributionsCount
      hasAnyContributions
      contributionCalendar {
        totalContributions
        weeks {
          firstDay
          contributionDays { date weekday contributionCount }
        }
      }
      commitContributionsByRepository(maxRepositories: 50) {
        contributions { totalCount }
        repository {
          nameWithOwner
          isPrivate
          isFork
          primaryLanguage { name }
          owner { login }
        }
      }
      pullRequestReviewContributionsByRepository(maxRepositories: 25) {
        contributions { totalCount }
        repository { nameWithOwner owner { login } }
      }
    }

    # Owned, non-fork repositories, biggest first: the HST and RPT inputs.
    topRepositories: repositories(
      first: 60
      privacy: PUBLIC
      isFork: false
      ownerAffiliations: OWNER
      orderBy: { field: STARGAZERS, direction: DESC }
    ) {
      totalCount
      nodes {
        name
        nameWithOwner
        description
        isArchived
        isTemplate
        stargazerCount
        forkCount
        diskUsage
        createdAt
        pushedAt
        primaryLanguage { name color }
        languages(first: 8, orderBy: { field: SIZE, direction: DESC }) {
          totalSize
          edges { size node { name color } }
        }
        watchers { totalCount }
        issues(states: OPEN) { totalCount }
        defaultBranchRef {
          target { ... on Commit { history(first: 0) { totalCount } } }
        }
      }
    }

    # Recent pull requests. Used to measure merge rate and whether the work
    # landed in somebody else's repository.
    pullRequests(
      first: 100
      orderBy: { field: CREATED_AT, direction: DESC }
    ) {
      totalCount
      nodes {
        createdAt
        mergedAt
        closedAt
        state
        additions
        deletions
        changedFiles
        title
        merged
        baseRepository {
          nameWithOwner
          isFork
          stargazerCount
          owner { login }
        }
      }
    }

    issues(first: 1, orderBy: { field: CREATED_AT, direction: DESC }) { totalCount }
  }
}
"""

# Best-effort. Any error is logged and the metrics fall back to zero.
EXTRAS_QUERY = """
query SigilExtras($login: String!) {
  user(login: $login) {
    sponsors(first: 1) { totalCount }
    sponsoring(first: 1) { totalCount }
    repositoryDiscussions(first: 1) { totalCount }
    repositoryDiscussionComments(first: 1) { totalCount }
    starredRepositories(first: 1) { totalCount }
  }
}
"""

# Issues other people opened on repositories this user owns: the clearest
# single signal that a project has users. Search is cheaper here than paging
# every repository's issue list.
FOREIGN_ISSUES_QUERY = """
query SigilForeignIssues($q: String!) {
  search(query: $q, type: ISSUE, first: 1) { issueCount }
}
"""

# Checks existence and account type without paying for the full payload.
ACCOUNT_TYPE_QUERY = """
query SigilAccountType($login: String!) {
  repositoryOwner(login: $login) {
    __typename
    login
    ... on User { databaseId name avatarUrl(size: 460) }
    ... on Organization { databaseId name avatarUrl(size: 460) }
  }
}
"""

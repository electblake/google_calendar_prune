# GAM Project Bootstrap Review (For Calendar Quickstart Workflow)

This review captures how `GAM` can be used for project/bootstrap tasks related to Google API access.

Sources reviewed:

- https://github.com/GAM-team/GAM
- https://github.com/GAM-team/GAM/wiki/Authorization
- https://github.com/GAM-team/GAM/wiki/How-to-Install-GAM7
- Local installed command grammar:
  - `/Users/blake/.local/share/mise/installs/gam/7.34.03/GamCommands.txt`

Captured on: 2026-03-02

## Local Tooling Check

Using `gam --version` in this workspace:

- GAM version: `7.34.03`
- Install type: `pyinstaller`

## Relevant GAM Commands (Current Grammar)

From local `GamCommands.txt`:

```text
gam create|add project [<EmailAddress>] [<ProjectID>]
gam create project [admin <EmailAddress>] [project <ProjectID>]
        [appname <String>] [supportemail <EmailAddress>]
        [projectname <ProjectName>] [parent <String>]
        [saname <ServiceAccountName>] [sadisplayname <ServiceAccountDisplayName>]
        [sadescription <ServiceAccountDescription>]
        [(algorithm KEY_ALG_RSA_1024|KEY_ALG_RSA_2048)|
         (localkeysize 1024|2048|4096 [validityhours <Number>])|
         (yubikey yubikey_pin yubikey_slot AUTHENTICATION|SIGNATURE yubikey_serialnumber <Number>)|
         nokey]

gam use project [<EmailAddress>] [<ProjectID>]
gam use project [admin <EmailAddress>] [project <ProjectID>] ...

gam update project [[admin] <EmailAddress>] [<ProjectIDEntity>]
gam delete project [[admin] <EmailAddress>] [<ProjectIDEntity>]
gam show projects [[admin] <EmailAddress>] [all|<ProjectIDEntity>] ...
gam print projects [[admin] <EmailAddress>] [all|<ProjectIDEntity>] ...
gam info currentprojectid
```

## Permission/Policy Preconditions Called Out By GAM Docs

From GAM Authorization wiki, project creation can fail unless these are in place:

- In Admin console, **Google Cloud Platform** additional service is ON for OU/group containing the admin used by GAM.
- In **Cloud Resource Manager API settings**, **Allow users to create projects** is checked.
- If API controls block untrusted apps, **GAM Project Creation** app may need to be marked trusted before `gam create project`.
- If service-account key upload is blocked by org policy, org policy override may be required (or run a no-key path).

## What `gam create project` Automates

Per GAM install and authorization docs, the command typically automates:

- GCP project creation
- Enabling a broad API set (includes `calendar-json.googleapis.com`)
- Consent-screen setup for GAM usage
- Service account creation and key handling (`oauth2service.json`)
- Prompting for Desktop OAuth client ID + secret, then writing GAM client auth data (`client_secrets.json`)

## Gap To Note For Python Quickstart

Google Calendar Python quickstart still expects:

- `credentials.json` in the working directory (Desktop OAuth client JSON)
- User OAuth run in the sample to generate `token.json`

So even when GAM sets up project/auth artifacts for GAM itself, keep a clear path to provide quickstart `credentials.json` for this repo workflow.

## Suggested Bootstrap Path For This Repo

1. Create or prepare project:
   - New project: `gam create project admin <admin-email> project <project-id>`
   - Existing project: `gam use project admin <admin-email> project <project-id>`
2. Confirm project visibility:
   - `gam show projects admin <admin-email> current`
3. Ensure Desktop OAuth client exists in the selected project.
4. Save the downloaded Desktop client file as `credentials.json` in this repo working directory.
5. Install Python deps and run the quickstart sample.

## Direct References

- GAM Authorization wiki: https://github.com/GAM-team/GAM/wiki/Authorization
- GAM install flow examples: https://github.com/GAM-team/GAM/wiki/How-to-Install-GAM7
- GAM repository root: https://github.com/GAM-team/GAM

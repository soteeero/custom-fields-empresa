# Custom Fields Autofill for Splunk ES 8

Splunk Enterprise Security 8.8 creates investigations with empty custom fields, even when the findings
carry the values. This app fills them: every minute a scheduled search runs the alert action
`custom_fields_autofill`, which reads the open investigations, takes the values of the linked findings
from the `notable` index, validates each value against the type of the custom field and writes only the
empty fields. A value chosen by an analyst is never overwritten.

## Install

1. Install the package (*Apps > Manage Apps > Install app from file*). No restart is needed.
2. Create a service user with only the role `custom_fields_autofill` (created by the app). Use a long
   random password that nobody keeps: nobody logs in with this user.
3. *Settings > Searches, reports, and alerts*, app `custom_fields_autofill`, search
   **Custom fields autofill**: *Edit > Edit permissions* and change the owner to the service user;
   then *Edit > Edit schedule* and enable the schedule. The action runs with the session of the owner,
   so it never has more permissions than the role.
4. Adjust the map (`param.mapa`) in `local/alert_actions.conf` if your custom fields have other names.

## Map

JSON object: `{"<custom field of the investigation>": "<field of the finding>"}`. Names accept letters,
digits and `_` only. Fields that are not in the map (for example a false positive flag) stay with the
analyst.

## Log

`$SPLUNK_HOME/var/log/splunk/custom_fields_autofill.log`, also searchable with
`index=_internal source=*custom_fields_autofill.log`.

## Role `custom_fields_autofill`

`search` (index `notable` only), `schedule_search`, `run_sendalert`, `mc_investigation_read`, `mc_investigation_write`,
`edit_notable_events` and `mc_incident_settings_read`. The write capabilities are the ones the
Mission Control API requires to change the custom fields; they also allow other changes to
investigations, which is why the user must be used only by this app.

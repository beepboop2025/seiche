# First message: check the connection

Send this to the agent once its settings are in place:

> List the Seiche tools you can see; there should be eight. Call `source_rights_status` and
> `data_health` and tell me in five lines what may be shown, which sources are late or at fault,
> and the day of the newest figure. Then write one desk brief, so that I see the form. Create no
> scheduled jobs yet.

If the list is empty, look at `mcp_servers` in `config.yaml` and at the name of the toolset under
`platform_toolsets`.

---
title: Loxone Miniserver
description: Instructions on how to integrate a Loxone Miniserver with Home Assistant.
ha_categories:
  - hubs_protocols.building_automation
  - hubs_protocols.smart_home_hubs
# Placeholder: the release that merges the first core pull request sets this.
ha_release: "2027.x"
ha_iot_class: Local Push
ha_config_flow: true
ha_codeowners:
  - '@alxzndr'
ha_domain: loxone_miniserver
ha_integration_type: hub
# Only the platforms of the first core pull request. Each later pull request adds its own.
ha_platforms:
  - switch
# Placeholder: the tier the manifest declares in the merged pull request.
ha_quality_scale: bronze
---

The **Loxone Miniserver** {% term integration %} connects Home Assistant to a [Loxone](https://www.loxone.com) Miniserver.
The Miniserver is the central controller of a Loxone smart home installation.
It runs the building logic that you program in Loxone Config.

The integration talks to the Miniserver over its local web service and websocket, at the address you enter.
The Miniserver pushes every change to Home Assistant, so nothing is polled.

Use case: you keep the building logic on the Miniserver, where it keeps running when Home Assistant is down.
Home Assistant adds dashboards, automations, and devices that Loxone does not support itself.

## Supported devices

The integration works with every Miniserver generation that serves the local API:

- Miniserver (Gen 1)
- Miniserver Go (Gen 1)
- Miniserver (Gen 2)
- Miniserver Go (Gen 2)
- Miniserver Compact

The Miniserver must run firmware 10.2 or newer.

## Unsupported devices

The following devices are not supported by the integration:

- A Miniserver with firmware older than 10.2.
- Loxone Audioserver and Loxone Intercom as stand-alone devices.
  The integration only sees the controls that the Miniserver itself reports.
- Loxone Cloud services.

## Prerequisites

1. In Loxone Config, create a user for Home Assistant, for example `homeassistant`.
2. Give that user access to the controls Home Assistant should see and operate.
3. Save the program to the Miniserver.
4. Make sure Home Assistant can reach the Miniserver on its web port.
   This is port 80 for HTTP, or port 443 for HTTPS.
5. Optional: give the Miniserver a fixed IP address or a DHCP reservation in your router.

User names on the Miniserver are case-sensitive.

{% include integrations/config_flow.md %}

{% configuration_basic %}
Host:
  description: "The host name or IP address of the Miniserver on your network, for example `192.0.2.10`. For an HTTPS connection, use the Miniserver's dynamic DNS name: its certificate does not cover an IP address."
Port:
  description: "The port of the Miniserver's web server. This is usually 80 for HTTP or 443 for HTTPS. The port does not decide encryption: **Use HTTPS** does."
Use HTTPS:
  description: "Connect over HTTPS and an encrypted websocket. Only the Miniserver Gen 2 and the Miniserver Compact offer this. The Miniserver (Gen 1) uses plain HTTP and encrypts the login itself."
Verify the certificate:
  description: "Only shown when **Use HTTPS** is on. Checks the Miniserver's HTTPS certificate. Turn it off only if the Miniserver uses a certificate that your Home Assistant does not trust."
Username:
  description: "The Miniserver user you created for Home Assistant. User names are case-sensitive."
Password:
  description: "The password of that Miniserver user."
{% endconfiguration_basic %}

The integration connects and logs in before it saves anything.
A wrong address or password shows an error on the form, not later.

The Miniserver's serial number identifies the entry, so you cannot add the same Miniserver twice.
The entry takes the Miniserver's name from Loxone Config.

## Supported functionality

The integration creates one device for the Miniserver itself.
Each Loxone control that becomes an entity gets its own device, connected through the Miniserver device.
The control's name in Loxone Config is the device name.

A control's room in Loxone Config becomes the area of its device in Home Assistant.
The integration creates the area when it does not exist yet.
When you move a device to another area yourself, the integration leaves it there.

### Switches

- **Switch**
  - **Description**: A Loxone control of the type **Switch**, such as a virtual input shown as a switch. Turning it on or off sends the command to the Miniserver.
  - **Name**: The switch takes the name of its device.
  - **Remarks**: The state is what the Miniserver reports. Until the Miniserver reports a value, the switch shows as unknown.

Every entity of the integration carries a `locked` attribute.
While a control is locked, the entity also shows `locked_by` and `lock_reason`.
A locked control refuses commands with an error.
When the Miniserver reports who holds the lock, the error names it.

## Loxone Miniserver automation examples

{% include docs/paste_yaml_tip.md %}

### Automation: Turn on a Loxone switch at sunset

This example turns on an outdoor light that is wired to a Loxone **Switch** control.

- **Trigger**: Sun: sunset
- **Action**: Switch: Turn on, with the Loxone switch as the target

{% details "YAML example for turning on a Loxone switch at sunset" %}

{% example %}
automation: |
  alias: "Turn on the garden light at sunset"
  triggers:
    - trigger: sun
      event: sunset
  actions:
    - action: switch.turn_on
      target:
        entity_id: switch.garden_light
{% endexample %}

{% enddetails %}

## Data updates

The Miniserver pushes every state change over the websocket connection, so the integration does not poll.
An entity has no state until the Miniserver reports one.
A command never changes the state shown in Home Assistant: the state follows the Miniserver's next report.

The integration keeps the connection alive every 30 seconds.
When nothing arrives for 90 seconds, the integration treats the connection as lost and reconnects.
The wait between attempts grows from about a second to at most five minutes.
While the connection is down, the entities show as unavailable.
They come back by themselves when the connection returns.
Losing and restoring the connection are each logged once.

## Known limitations

- The integration only creates switches for Loxone **Switch** controls so far.
  Other Loxone controls do not create entities yet.
- The integration cannot change the Loxone Config program.
  It only sends the commands a control accepts.
- Configuration through YAML is not supported.

## Troubleshooting

{% details "Can't set up the Miniserver" %}

### Symptom: "Could not connect to the Miniserver"

When you add the Miniserver, the form shows this message.

#### Description

Home Assistant did not get an answer from the Miniserver at the host and port you entered.

#### Resolution

1. Check that the Miniserver is powered and on the network.
2. Check the host and the port.
3. Turn **Use HTTPS** off for a Miniserver (Gen 1), which does not offer HTTPS.
4. For HTTPS, use the Miniserver's dynamic DNS name as the host.

### Symptom: "The Miniserver refused the user name or password"

#### Description

The Miniserver did not accept the credentials.

#### Resolution

1. Check the user name, including upper- and lowercase letters.
2. Check the password in Loxone Config.

### Symptom: "The Miniserver has temporarily blocked this user after failed logins"

#### Description

After repeated failed logins, the Miniserver blocks the user for a while.
Each new attempt during the block makes it last longer.

#### Resolution

1. Stop trying to log in.
2. Wait for the block to expire, or enable the user again in Loxone Config.
3. Try once more with the correct password.

### Symptom: "This Miniserver user is disabled or has expired"

#### Resolution

Enable the user in Loxone Config, then try again.

### Symptom: "The Miniserver runs firmware older than 10.2"

#### Resolution

Update the Miniserver with Loxone Config, then add it again.

{% enddetails %}

{% details "A switch does not respond" %}

### Symptom: Turning a switch on or off shows an error

#### Description

The Miniserver refused the command.
The error says why: the control is locked, read-only for this user, or the Miniserver did not answer in time.

#### Resolution

1. For a locked control, unlock it in the Loxone app or in the Loxone Config program.
2. For a read-only control, allow commands for the Home Assistant user in Loxone Config.
3. For a timeout, check the network connection to the Miniserver.

{% enddetails %}

## Removing the integration

This integration follows standard integration removal.

{% include integrations/remove_device_service.md %}

When you delete the entry, the integration also revokes its login token on the Miniserver.
If the Miniserver cannot be reached, the token expires by itself.

After you remove the integration, the Home Assistant user stays in your Loxone Config program.
Delete or disable that user in Loxone Config if you no longer need it.

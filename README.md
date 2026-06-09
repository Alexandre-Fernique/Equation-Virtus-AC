# Equation Virtus AC

Home Assistant custom integration for Equation Virtus air conditioners controlled through the Enki cloud.

This integration was built and tested with an Equation Virtus AC exposed by Enki as model `AD-WMACKC-U1`.

## Installation with HACS

1. Open HACS in Home Assistant.
2. Open the three-dot menu and select **Custom repositories**.
3. Add this repository URL:

   ```text
   https://github.com/TitoTB/Equation-Virtus-AC
   ```

4. Select category **Integration**.
5. Install **Equation Virtus AC**.
6. Restart Home Assistant.
7. Go to **Settings > Devices & services > Add integration** and search for **Equation Virtus AC**.

## Configuration

The integration uses your Enki email and password to authenticate against the Enki cloud API.

No credentials are stored outside Home Assistant's config entry storage.

## Entities

The integration creates:

- A `climate` entity for power, target temperature, HVAC mode, fan speed and horizontal swing.
- `sensor` entities for current state values.
- `select` entities for horizontal and vertical orientation.
- `switch` entities for Health, Frost protection, Quiet, Sleep and Self Clean.

## Supported Features

- Power on/off
- Target temperature
- HVAC mode
- Fan speed
- Horizontal and vertical orientation
- Health
- Frost protection
- Quiet
- Sleep
- Self Clean

## Notes

This is an unofficial integration and is not affiliated with Leroy Merlin, Adeo, Equation or Enki.

The integration depends on private Enki cloud endpoints, so it may stop working if Enki changes its API.

## Troubleshooting

Enable debug logging for the integration:

```yaml
logger:
  logs:
    custom_components.equation_virtus_ac: debug
```

After restarting Home Assistant, reproduce the issue and check the Home Assistant log.

## License

MIT

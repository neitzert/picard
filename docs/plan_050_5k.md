# PICARD 0.5.0 Master Plan: 5,000 Adapters

**Current count:** 1,112 registered adapters  
**Target:** 5,000 registered adapters  
**Delta:** 3,888 new adapters across 6 implementation waves

---

## Wave Map

| Wave | Primary categories | Range |
|------|--------------------|-------|
| 5 | Network protocol fields + file format stego batch 3 | 1,112 → 1,700 |
| 6 | SaaS platform note fields batch 2 | 1,700 → 2,300 |
| 7 | Science/research data formats + hardware/firmware | 2,300 → 2,800 |
| 8 | Industrial/OT + telecom + financial protocols | 2,800 → 3,300 |
| 9 | More SaaS + government/legal + misc/novel | 3,300 → 4,000 |
| 10 | Final sprint: language comments + remaining stego + novel substrates | 4,000 → 5,000 |

---

## Category 1: Network Protocol Metadata Fields (~300 adapters)

Every RFC-defined protocol exposes optional or metadata fields that accept arbitrary bytes. These are pure covert channels inside legitimate protocol framing.

### Transport layer
- `tcp-mss-option` -- MSS option value encodes 2 bytes per SYN
- `tcp-sack-permitted` -- SACK-permitted option presence as bit
- `tcp-timestamp-tsecr` -- TSecr field (echo reply) carries 4 bytes
- `tcp-md5sig-option` -- MD5 signature option key field
- `tcp-uto-option` -- User Timeout Option (RFC 5482) value
- `tcp-tfo-cookie` -- TFO (RFC 7413) cookie field
- `tcp-window-scale` -- shift count (3 bits of entropy per SYN)
- `udp-source-port-encoding` -- ephemeral source port encodes 2 bytes per datagram
- `sctp-user-data-padding` -- SCTP chunk padding bytes (RFC 4960 sec 3.3.1)
- `sctp-chunk-parameter` -- generic parameter TLV in INIT/INIT-ACK

### QUIC / HTTP/3
- `quic-connection-id` -- client-chosen connection ID (up to 20 bytes)
- `quic-transport-param-custom` -- unknown transport parameter (type >= 0x20) value
- `quic-crypto-frame` -- CRYPTO frame payload in Initial packet
- `quic-stream-id-encoding` -- stream ID bits (server vs client, bidi vs uni)
- `http3-settings-frame` -- unknown SETTINGS identifier value

### TLS
- `tls-session-ticket` -- session ticket data field (RFC 5077)
- `tls-sni-padding` -- SNI extension padding bytes after hostname
- `tls-alpn-protocol-name` -- custom ALPN protocol name string
- `tls-key-share-group` -- unknown named group value
- `tls-psk-identity` -- PSK identity hint field
- `tls-early-data` -- early_data extension in ClientHello

### HTTP
- `http-x-custom-header` -- arbitrary X- header name/value
- `http-forwarded-extension` -- unknown token in Forwarded header
- `http-via-comment` -- comment field in Via header
- `http-warning-text` -- warn-text field in Warning header (RFC 7234)
- `http2-settings-unknown` -- unknown SETTINGS parameter ID+value
- `http2-push-promise-stream` -- promised stream ID encoding

### BGP / routing
- `bgp-community-standard` -- 4-byte standard community value
- `bgp-community-extended` -- 8-byte extended community value
- `bgp-community-large` -- 12-byte large community value
- `bgp-path-attribute-spare` -- reserved bits in flags byte
- `bgp-open-capability` -- unknown capability code + data
- `bgp-notification-data` -- NOTIFICATION message data field

### OSPF / IS-IS / RIP
- `ospf-opaque-lsa-type1` -- link-local opaque LSA payload (type 9)
- `ospf-opaque-lsa-type2` -- area-scope opaque LSA payload (type 10)
- `ospf-opaque-lsa-type3` -- AS-scope opaque LSA payload (type 11)
- `isis-tlv10` -- IS-IS TLV type 10 authentication value
- `isis-tlv127` -- IP internal reachability info TLV spare bits
- `rip-route-tag` -- RIP route tag field (2 bytes per route)

### MPLS / overlay
- `mpls-exp-bits` -- 3-bit experimental field per label stack entry
- `mpls-bos-encoding` -- bottom-of-stack bit pattern across label stack
- `vxlan-vni-unused` -- reserved bits in VXLAN header
- `geneve-option-data` -- custom Geneve option TLV data
- `gre-key-field` -- GRE key field (4 bytes, RFC 2890)
- `gre-sequence-number` -- GRE sequence number field
- `nvgre-vsid` -- NVGRE virtual subnet ID (24 bits)

### ICMP / IGMP / DHCP
- `icmp-echo-data` -- ICMP echo request/reply data payload
- `icmp6-echo-data` -- ICMPv6 echo data payload
- `igmpv3-aux-data` -- IGMP v3 group record auxiliary data
- `dhcp-option43` -- vendor-specific option (code 43) data
- `dhcp-option125` -- vendor-identifying vendor-specific (code 125)
- `dhcp-option82-subopt` -- relay agent info sub-option data
- `dhcpv6-option17` -- vendor-specific information option

### DNS extensions
- `dns-edns0-custom` -- unknown EDNS0 option code + data
- `dns-cookie-server` -- EDNS COOKIE server cookie bytes
- `dns-padding-option` -- EDNS PADDING option content
- `dns-ede-extra` -- Extended DNS Errors extra-text field

### NTP / RADIUS / Diameter / LDAP / SNMP
- `ntp-extension-field` -- NTP extension field (RFC 7822) value
- `radius-vsa` -- RADIUS Vendor-Specific Attribute payload
- `diameter-avp-vendor` -- Diameter vendor-specific AVP data
- `ldap-extended-req-value` -- LDAP extended operation request value
- `snmp-oid-subtree` -- data encoded as OID arc values in vendor subtree

### SIP / SDP / RTCP / RTP
- `sip-user-to-user` -- SIP User-to-User header (RFC 7433) value
- `sip-x-custom` -- arbitrary SIP X- header
- `sip-p-asserted-identity` -- URI display-name field
- `sip-reason-phrase` -- Reason header phrase text
- `sdp-a-tool` -- SDP a=tool attribute value
- `sdp-a-custom` -- SDP a=x-picard attribute
- `rtcp-sdes-priv` -- RTCP SDES PRIV prefix + value
- `rtp-hdrext-onebyte` -- RTP one-byte header extension (RFC 5285)
- `rtp-hdrext-twobyte` -- RTP two-byte header extension

---

## Category 2: File Format Steganography Batch 3 (~400 adapters)

### 3D / CAD / geometry
- `stl-header` -- STL binary file header (80 bytes)
- `obj-comment` -- Wavefront OBJ comment lines (#)
- `fbx-custom-property` -- FBX custom user property
- `gltf-extras` -- glTF2 extras object on root or mesh
- `usd-metadata` -- USD customLayerData or assetInfo dict
- `ply-comment` -- PLY comment element line
- `off-header-comment` -- OFF file header comment
- `dxf-group999` -- DXF group code 999 comment record
- `step-file-description` -- STEP ISO 10303-21 FILE_DESCRIPTION
- `iges-comment` -- IGES start section comment record
- `ifc-file-description` -- IFC STEP file description field
- `x3d-metadata-string` -- X3D MetadataString node
- `vrml-def-name` -- VRML DEF identifier name
- `openscad-comment` -- OpenSCAD comment block
- `amf-metadata` -- AMF metadata element
- `3mf-extension-metadata` -- 3MF custom namespace metadata
- `collada-asset-contributor` -- COLLADA asset/contributor/comments

### Archive formats
- `zip-file-comment` -- ZIP end-of-central-directory comment (up to 65535 bytes)
- `zip-extra-field` -- ZIP extra field per local file entry
- `rar-comment` -- RAR archive comment block
- `7z-file-info-comment` -- 7-Zip internal file comment metadata
- `tar-pax-extended` -- TAR PAX extended header custom keyword
- `cpio-filename-padding` -- CPIO newc name field padding alignment
- `xar-toc-metadata` -- XAR TOC metadata XML element
- `cab-cabinet-comment` -- CAB cabinet reserved fields
- `lha-comment` -- LHA archive comment field
- `ar-archive-comment` -- BSD/GNU ar symbol table comment

### Executable / binary formats
- `elf-note-section` -- ELF .note section (type 1 = build ID range)
- `pe-version-string` -- PE StringFileInfo comments value
- `pe-rich-header` -- PE rich header padding (stub comment area)
- `macho-lc-note` -- Mach-O LC_NOTE load command data
- `wasm-custom-section` -- WebAssembly custom section (name + bytes)
- `java-class-sourcefile` -- Java class file SourceFile attribute
- `dotnet-assembly-description` -- .NET AssemblyDescriptionAttribute
- `python-pyc-docstring` -- Python .pyc top-level module docstring const
- `lua-chunk-name` -- Lua bytecode chunk name field

### Config / markup / data
- `json5-comment` -- JSON5 line/block comment
- `hocon-comment` -- HOCON comment (both # and //)
- `cue-doc-comment` -- CUE package doc comment
- `jsonnet-comment` -- Jsonnet comment block
- `starlark-docstring` -- Starlark function docstring
- `bazel-build-comment` -- Bazel BUILD file comment
- `hcl-comment` -- HashiCorp HCL comment block
- `pkl-docstring` -- Pkl module docstring
- `dhall-note` -- Dhall line comment note
- `ron-comment` -- Rusty Object Notation comment
- `kdl-comment` -- KDL document comment
- `toml-comment` -- TOML inline comment (already in wave 4 as toml-comment; check dedup)
- `capnp-annotation` -- Cap'n Proto file annotation
- `flatbuffers-file-ident` -- FlatBuffers file identifier (4 bytes)
- `asn1-comment` -- ASN.1 source comment block
- `idl-comment` -- CORBA/OMG IDL comment
- `thrift-comment` -- Apache Thrift IDL comment
- `protobuf-comment` -- Protobuf .proto file comment (distinct from unknown field)

### Document formats
- `odt-meta-description` -- OpenDocument meta:description field
- `ods-meta-comment` -- OpenDocument spreadsheet meta comment
- `odp-meta-subject` -- OpenDocument presentation subject
- `rtf-info-comment` -- RTF \\info group comment field
- `docx-core-properties` -- Word core properties description
- `pptx-core-properties` -- PowerPoint core properties description
- `xlsx-core-properties` -- Excel core properties description
- `pdf-info-subject` -- PDF Info dict Subject entry
- `pdf-info-keywords` -- PDF Info dict Keywords entry
- `epub-dc-description` -- EPUB OPF dc:description element
- `mobi-exth-description` -- MOBI EXTH record type 103

### Image formats (additional beyond wave 1-2)
- `heic-metadata` -- HEIC EXIF/XMP metadata (already in wave 4; check dedup)
- `avif-metadata` -- AVIF EXIF/XMP metadata (check dedup)
- `webp-exif-chunk` -- WebP EXIF chunk data
- `bmp-reserved-header` -- BMP reserved bytes in file header
- `tga-image-id` -- TGA image ID field (up to 255 bytes)
- `pcx-unused-header` -- PCX reserved/unused header bytes
- `psd-image-resources` -- PSD image resource block (type 0x0410 etc.)
- `xcf-comment-parasite` -- GIMP XCF gimp-comment parasite
- `ico-reserved-bits` -- ICO directory reserved field

### Audio formats (additional)
- `wav-list-chunk` -- WAV LIST INFO ICMT comment chunk
- `aac-id3v2` -- AAC file ID3v2 tag comment frame
- `wma-extended-content` -- WMA extended content description
- `dsf-id3v2` -- DSF (DSD) ID3v2 tag
- `m4b-itunes-comment` -- M4B audiobook iTunes comment atom
- `ape-tag-comment` -- APE tag Comment item

---

## Category 3: SaaS Platform Note Fields Batch 2 (~600 adapters)

### CRM systems
- `close-crm-note` -- Close CRM activity note body
- `copper-crm-note` -- Copper (formerly ProsperWorks) activity note
- `keap-note` -- Keap (Infusionsoft) contact note
- `agile-crm-note` -- Agile CRM contact note
- `capsule-crm-note` -- Capsule CRM note body
- `sugarcrm-call-desc` -- SugarCRM call description field
- `vtiger-note` -- vtiger CRM note body
- `zoho-crm-note` -- Zoho CRM note content
- `streak-note` -- Streak pipeline box note
- `nimble-note` -- Nimble contact note
- `less-annoying-note` -- Less Annoying CRM note
- `onepagecrm-note` -- OnePageCRM contact note
- `nutshell-note` -- Nutshell CRM activity note
- `insightly-note` -- Insightly CRM note
- `spiro-note` -- Spiro AI note
- `salesflare-note` -- Salesflare contact note
- `folkapp-note` -- Folk CRM note
- `attio-note` -- Attio record note

### Customer support
- `helpscout-note` -- Help Scout conversation note
- `groove-note` -- Groove ticket note
- `front-comment` -- Front conversation comment
- `gorgias-note` -- Gorgias ticket internal note
- `kustomer-note` -- Kustomer conversation note
- `gladly-note` -- Gladly conversation note
- `dixa-note` -- Dixa conversation note
- `liveagent-note` -- LiveAgent ticket note
- `happyfox-note` -- HappyFox ticket private note
- `kayako-note` -- Kayako conversation note
- `freshservice-note` -- Freshservice ticket note
- `jira-service-note` -- Jira Service Management note
- `re-amaze-note` -- Re:amaze conversation note
- `tidio-note` -- Tidio chat note
- `crisp-note` -- Crisp conversation note
- `chatwoot-note` -- Chatwoot conversation private note
- `osticket-note` -- osTicket internal note
- `uvdesk-note` -- UVdesk ticket note
- `hesk-note` -- HESK ticket note
- `spiceworks-note` -- Spiceworks ticket note

### Email marketing
- `convertkit-note` -- ConvertKit subscriber note
- `aweber-note` -- AWeber subscriber note
- `getresponse-note` -- GetResponse contact note
- `activecampaign-note` -- ActiveCampaign contact note
- `drip-note` -- Drip subscriber note
- `omnisend-note` -- Omnisend contact note
- `mailerlite-note` -- MailerLite subscriber note
- `campaignmonitor-note` -- Campaign Monitor subscriber note
- `benchmark-note` -- Benchmark Email contact note
- `icontact-note` -- iContact contact note
- `constantcontact-note` -- Constant Contact contact note
- `moosend-note` -- Moosend subscriber tag/note
- `sendinblue-note` -- Brevo (Sendinblue) contact note
- `flodesk-note` -- Flodesk subscriber note
- `maropost-note` -- Maropost contact note

### Project and task management
- `nuclino-page` -- Nuclino page content body
- `slite-page` -- Slite document content
- `tettra-page` -- Tettra page content
- `slab-post` -- Slab post content
- `confluence-inline-comment` -- Confluence inline comment text
- `github-issue-body` -- GitHub issue description body
- `gitlab-issue-body` -- GitLab issue description
- `linear-issue-desc` -- Linear issue description body
- `shortcut-story-desc` -- Shortcut (Clubhouse) story description
- `taiga-issue-desc` -- Taiga issue description
- `youtrack-issue-comment` -- YouTrack issue comment text
- `redmine-issue-note` -- Redmine journal note
- `openproject-note` -- OpenProject work package note
- `phabricator-task-desc` -- Phabricator task description
- `tuleap-artifact-desc` -- Tuleap artifact field value
- `targetprocess-desc` -- Targetprocess entity description
- `pivotal-tracker-note` -- Pivotal Tracker story description

### Finance and accounting
- `quickbooks-memo` -- QuickBooks transaction memo field
- `xero-description` -- Xero transaction description line
- `freshbooks-note` -- FreshBooks invoice note
- `wave-transaction-note` -- Wave Accounting transaction note
- `zohobooks-note` -- Zoho Books payment note
- `sage-memo` -- Sage 50 transaction memo
- `netsuite-memo` -- NetSuite transaction memo field
- `bill-com-note` -- Bill.com invoice note
- `divvy-memo` -- Divvy transaction memo
- `expensify-comment` -- Expensify expense comment
- `brex-memo` -- Brex transaction memo
- `ramp-memo` -- Ramp transaction memo
- `airbase-note` -- Airbase purchase note
- `spendesk-note` -- Spendesk expense note
- `freeagent-note` -- FreeAgent transaction note
- `debitoor-note` -- Debitoor invoice note
- `zoho-invoice-note` -- Zoho Invoice note to client
- `stripe-invoice-memo` -- Stripe invoice memo field (distinct from metadata)

### HR and payroll
- `lever-note` -- Lever candidate note
- `workable-note` -- Workable applicant note
- `smartrecruiters-note` -- SmartRecruiters applicant note
- `icims-note` -- iCIMS applicant note
- `bullhorn-note` -- Bullhorn candidate note
- `gusto-note` -- Gusto employee note
- `rippling-note` -- Rippling employee note
- `personio-note` -- Personio employee note
- `hibob-note` -- HiBob employee note
- `lattice-note` -- Lattice employee note
- `cultureamp-note` -- Culture Amp comment
- `15five-note` -- 15Five check-in comment
- `leapsome-note` -- Leapsome feedback note
- `workday-comment` -- Workday business process comment (distinct from workday-field)
- `bamboohr-note` -- BambooHR employee note (distinct from bamboohr-field)
- `greenhouse-note-body` -- Greenhouse applicant note body
- `ashby-note` -- Ashby candidate note
- `teamtailor-note` -- Teamtailor candidate note
- `recruitee-note` -- Recruitee candidate note

### Video conferencing and async
- `zoom-meeting-agenda` -- Zoom meeting agenda field
- `google-meet-note` -- Google Meet space description
- `ringcentral-note` -- RingCentral call log note
- `dialpad-note` -- Dialpad call note
- `loom-description` -- Loom video description
- `vidyard-description` -- Vidyard video description
- `wistia-description` -- Wistia video description
- `vimeo-showcase-desc` -- Vimeo showcase description (distinct from vimeo-description)
- `miro-card-desc` -- Miro card description
- `mural-note` -- MURAL sticky note

### E-commerce
- `bigcommerce-product-desc` -- BigCommerce product description
- `prestashop-product-desc` -- PrestaShop product description
- `squarespace-page-note` -- Squarespace page SEO description
- `ecwid-product-note` -- Ecwid product description
- `swell-order-note` -- Swell.is order note
- `medusa-product-desc` -- Medusa.js product description
- `vendure-product-desc` -- Vendure product description
- `bagisto-product-desc` -- Bagisto product description
- `sylius-product-desc` -- Sylius product description
- `thirtybees-product-desc` -- thirty bees product description
- `opencart-product-desc` -- OpenCart product description (distinct from opencart-product)
- `cs-cart-product-desc` -- CS-Cart product description
- `nopcommerce-product-desc` -- nopCommerce product description

### Marketing and automation
- `pardot-note` -- Salesforce Pardot prospect note
- `marketo-note` -- Marketo lead note
- `eloqua-note` -- Oracle Eloqua contact note
- `acton-note` -- Act-On contact note
- `sharpspring-note` -- SharpSpring contact note
- `ontraport-note` -- Ontraport contact note
- `infusionsoft-note` -- Infusionsoft (Keap) note body
- `hubspot-note-body` -- HubSpot engagement note body (distinct from hubspot-contact-prop)
- `iterable-data-field` -- Iterable user data field
- `sailthru-var` -- Sailthru user var field
- `klaviyo-property` -- Klaviyo profile property (distinct from klaviyo)
- `sendgrid-custom-field` -- SendGrid custom contact field
- `customer-io-attribute` -- Customer.io person attribute

### DevTools and monitoring
- `sentry-release-desc` -- Sentry release description (distinct from sentry-breadcrumb)
- `datadog-dashboard-desc` -- Datadog dashboard description (distinct from datadog-event)
- `grafana-alertrule-note` -- Grafana alert rule annotation note
- `victorops-note` -- VictorOps (Splunk On-Call) incident note
- `statuspage-update` -- Statuspage incident update body
- `incidentio-note` -- Incident.io incident note
- `opsgenie-alert-note` -- OpsGenie alert extra note
- `firehydrant-note` -- FireHydrant incident note
- `rootly-note` -- Rootly incident note
- `blameless-note` -- Blameless SRE note
- `squadcast-note` -- Squadcast incident note
- `ilert-note` -- iLert alert note
- `zenduty-note` -- Zenduty incident note
- `xmatters-note` -- xMatters event comment
- `splunk-saved-search-desc` -- Splunk saved search description
- `elastic-dashboard-desc` -- Elasticsearch dashboard description
- `dynatrace-note` -- Dynatrace problem note
- `appdynamics-note` -- AppDynamics policy note
- `newrelic-dashboard-desc` -- New Relic dashboard description (distinct from newrelic-event)

---

## Category 4: Science and Research Data Formats (~200 adapters)

### Astronomy / physics
- `fits-comment-card` -- FITS COMMENT keyword card (72 chars)
- `fits-history-card` -- FITS HISTORY keyword card
- `fits-hierarch-card` -- FITS HIERARCH keyword (long key=value)
- `votable-description` -- VOTable DESCRIPTION element
- `asdf-metadata` -- ASDF tree metadata dict entry
- `root-tfile-title` -- ROOT TFile title string
- `root-ttree-title` -- ROOT TTree branch title
- `hdf5-dataset-attr` -- HDF5 dataset string attribute
- `hdf5-group-comment` -- HDF5 group comment attribute
- `netcdf-global-attr` -- NetCDF global string attribute
- `zarr-zattrs` -- Zarr array .zattrs JSON metadata
- `nwb-session-desc` -- NWB NWBFile session_description

### Chemistry / biology
- `sdf-comment-line` -- MDL SDF/MOL V3000 comment line
- `sdf-field-data` -- SDF data field value block
- `cif-comment` -- CIF data block comment line
- `pdb-remark` -- PDB REMARK record (types 1, 2, 465...)
- `cml-annotation` -- CML annotation element
- `jcamp-comments` -- JCAMP-DX COMMENTS block
- `fasta-description` -- FASTA sequence description line
- `fastq-comment` -- FASTQ header comment field
- `sam-comment` -- SAM format CO tag (comment)
- `vcf-comment` -- VCF variant comment field (#)
- `gff3-comment` -- GFF3 comment/pragma line
- `bed-track-desc` -- BED format track description
- `wig-track-desc` -- WIG track description
- `sra-experiment-desc` -- SRA experiment description
- `genbank-comment` -- GenBank flat file COMMENT section
- `embl-cc-line` -- EMBL CC (comment) line

### Neuroscience / EEG / imaging
- `nifti1-description` -- NIfTI-1 descrip field (80 bytes)
- `analyze-description` -- Analyze 7.5 descrip field
- `minc2-attr-comment` -- Minc2 attribute comment
- `edf-annotation` -- EDF+ annotation signal text
- `gdf-event-desc` -- GDF event description string
- `mef3-segment-desc` -- MEF3 segment description
- `bids-dataset-desc` -- BIDS dataset_description.json description
- `brainvision-header-comment` -- BrainVision .vhdr comment line
- `eeglab-comment` -- EEGLAB EEG.comments field
- `fieldtrip-comment` -- FieldTrip data.cfg.comment
- `openephys-exp-desc` -- Open Ephys experiment description
- `elan-annotation-label` -- ELAN annotation tier label

### Medical / health informatics
- `dicom-private-tag` -- DICOM private tag (0009xx10 range)
- `dicom-image-comments` -- DICOM tag (0020,4000) ImageComments
- `dicom-study-desc` -- DICOM StudyDescription (0008,1030)
- `hl7-fhir-extension` -- HL7 FHIR R4 extension valueString
- `hl7-v2-nte-segment` -- HL7 v2 NTE notes/comments segment
- `omop-cdm-note` -- OMOP CDM note_text field
- `openehr-text-element` -- openEHR DV_TEXT value
- `cda-comment` -- HL7 CDA narrative text comment

### Geoscience / environmental
- `hdf-eos5-metadata` -- HDF-EOS5 StructMetadata string
- `geotiff-image-desc` -- GeoTIFF ImageDescription tag
- `shapefile-dbf-note` -- Shapefile DBF attribute note column
- `geopackage-metadata` -- GeoPackage md_metadata content field
- `wcs-coverage-desc` -- OGC WCS coverage description
- `grib2-local-use` -- GRIB2 Section 2 (local use) data
- `netcdf-cf-comment` -- NetCDF CF convention comment attribute
- `las-vlr-description` -- LAS/LAZ Variable Length Record description
- `e57-description` -- E57 point cloud description field

### Materials / engineering
- `isa-tab-investigation-desc` -- ISA-Tab investigation description
- `mzml-userparam` -- mzML userParam element
- `mzxml-comment` -- mzXML comment child element
- `nexus-note` -- NeXus HDF5 NX_note group
- `idf-comment` -- EnergyPlus IDF comment line
- `gbxml-description` -- gbXML Description element
- `ifc-description` -- IFC entity Description attribute (general)
- `step-ap214-note` -- STEP AP214 note annotation element

---

## Category 5: Hardware and Firmware Substrates (~150 adapters)

- `smbios-oem-string` -- SMBIOS type 11 OEM string slot
- `smbios-group-name` -- SMBIOS type 14 group association name
- `smbios-bios-release` -- SMBIOS type 0 BIOS release date padding
- `smbios-chassis-sku` -- SMBIOS type 3 chassis SKU number
- `smbios-system-sku` -- SMBIOS type 1 system SKU number
- `pcie-config-vendor-ext` -- PCIe config space bytes 0x40-0xFF vendor extension
- `nvme-vs-field` -- NVMe Identify Controller VS field (1024 bytes)
- `scsi-inquiry-vendor-ext` -- SCSI INQUIRY page 0x83 vendor extension
- `ata-identify-vendor` -- ATA IDENTIFY DEVICE words 130-159
- `smart-vendor-attr` -- SMART attribute 0xE0-0xFE vendor-specific data
- `ipmi-sel-oem-record` -- IPMI SEL record type 0xC0 manufacturer-defined bytes
- `ipmi-fru-board-custom` -- IPMI FRU board area custom field
- `ipmi-fru-product-asset` -- IPMI FRU product area asset tag
- `ipmi-fru-chassis-extra` -- IPMI FRU chassis area extra bytes
- `bmc-idrac-job-name` -- Dell iDRAC job name field
- `bmc-ilo-setting-comment` -- HPE iLO BIOS setting comment
- `bmc-ipmi-chassis-name` -- IPMI chassis name (via ipmi-chassis-identify)
- `tpm-nv-index-policy` -- TPM2 NV index authorization policy data
- `uefi-var-custom` -- UEFI runtime variable vendor namespace
- `gpu-vbios-oem` -- GPU VBIOS OEM string table entry
- `nic-eeprom-vendor` -- NIC EEPROM vendor-specific area
- `usb-serial-string` -- USB device serial number string descriptor
- `usb-manufacturer-string` -- USB iManufacturer string descriptor slot
- `usb-product-string` -- USB iProduct string descriptor slot
- `pcie-dsn-capability` -- PCIe Device Serial Number capability lower DWORD
- `ssd-vendor-log` -- M.2/SATA SSD vendor-specific log page
- `raid-event-comment` -- RAID controller event log description field
- `fc-port-symbolic-name` -- Fibre Channel port symbolic name
- `fc-node-symbolic-name` -- Fibre Channel node symbolic name
- `infiniband-node-desc` -- InfiniBand node description field
- `ocp-nic-vpd` -- OCP NIC Vital Product Data field
- `dimm-spd-manufacturer` -- DDR SPD Part Number bytes (18 bytes)
- `cpu-microcode-comment` -- Intel/AMD microcode update comment field

---

## Category 6: Industrial and OT Protocol Fields (~200 adapters)

### IEC 61850 / power grid
- `iec61850-goose-dataset` -- IEC 61850 GOOSE dataset name
- `iec61850-mms-filename` -- IEC 61850 MMS filename string
- `iec61850-report-desc` -- IEC 61850 report control block description
- `iec61850-logical-node-desc` -- IEC 61850 logical node description attribute
- `iec61850-data-object-desc` -- IEC 61850 data object description

### DNP3 / SCADA
- `dnp3-app-note` -- DNP3 application-layer internal indication encoding
- `dnp3-object-string` -- DNP3 object group 110 (octet string) value
- `dnp3-virtual-terminal` -- DNP3 virtual terminal object group 112

### BACnet / building automation
- `bacnet-object-description` -- BACnet object Description property
- `bacnet-object-name` -- BACnet object Name property
- `bacnet-event-message` -- BACnet event message text
- `bacnet-profile-name` -- BACnet profile name property

### OPC-UA / process automation
- `opcua-node-display-name` -- OPC-UA node DisplayName text
- `opcua-node-description` -- OPC-UA node Description text
- `opcua-browse-name` -- OPC-UA node BrowseName namespace URI
- `opcua-custom-node` -- OPC-UA custom namespace node string value
- `opcua-annotation` -- OPC-UA AnnotationDataType Text field

### Fieldbus protocols
- `profinet-device-name` -- PROFINET device type name
- `profinet-annotation` -- PROFINET annotation string
- `modbus-device-id-object` -- Modbus device identification object 0x82
- `ethercat-sdo-device-name` -- EtherCAT CoE SDO 0x1008 device name
- `powerlink-vendor-param` -- POWERLINK manufacturer object 0x2000-0x5FFF
- `sercos-manufacturer-ext` -- SERCOS III AT manufacturer extension
- `cc-link-manufacturer` -- CC-Link IE manufacturer area (6 bytes)
- `devicenet-manufacturer-name` -- DeviceNet object 0x01 attribute 7
- `canopen-device-name` -- CANopen object 0x1008 manufacturer device name
- `canopen-hw-version` -- CANopen object 0x1009 hardware version
- `canopen-sw-version` -- CANopen object 0x100A software version

### Process instrumentation
- `foundation-fieldbus-tag` -- Foundation Fieldbus tag description
- `hart-device-message` -- HART device message variable (32 ASCII chars)
- `hart-device-tag` -- HART device tag (8 ASCII chars)
- `wirelesshart-network-tag` -- WirelessHART network tag
- `isa100-device-tag` -- ISA100.11a device tag attribute
- `profibus-ident-number` -- PROFIBUS ident number encoding
- `io-link-system-command` -- IO-Link system command data parameter

### Wireless / smart home
- `zigbee-manufacturer-name` -- Zigbee basic cluster manufacturer name attribute
- `zigbee-location-desc` -- Zigbee basic cluster location description
- `zwave-manufacturer-specific` -- Z-Wave manufacturer specific CC data
- `zwave-node-naming` -- Z-Wave node naming and location CC
- `enOcean-manufacturer-id` -- EnOcean EEP manufacturer ID field
- `knx-datapoint-comment` -- KNX group address description (via ETS)
- `dali-instance-name` -- DALI input device instance name
- `mbus-secondary-address` -- M-Bus secondary address manufacturer field
- `lorawan-fopts` -- LoRaWAN FOpts (frame options) encoding
- `lorawan-payload-custom` -- LoRaWAN application payload custom port
- `sigfox-payload` -- Sigfox 12-byte uplink payload
- `nbiot-non3gpp-ext` -- NB-IoT non-3GPP extension header
- `thread-network-name` -- Thread network name attribute
- `matter-label-list` -- Matter Label cluster LabelList entry

---

## Category 7: Telecommunications Protocol Fields (~150 adapters)

- `sip-user-to-user` -- SIP User-to-User header RFC 7433
- `sip-x-custom` -- SIP X-Custom arbitrary header
- `sip-p-asserted-id` -- SIP P-Asserted-Identity display name
- `sip-reason-phrase` -- SIP Reason header phrase
- `sip-call-info-purpose` -- SIP Call-Info purpose parameter
- `sip-alert-info-display` -- SIP Alert-Info header display
- `sdp-a-tool` -- SDP a=tool attribute
- `sdp-a-custom` -- SDP a=x-picard custom attribute
- `sdp-s-session-name` -- SDP s= session name field
- `sdp-i-information` -- SDP i= session information field
- `rtcp-sdes-priv` -- RTCP SDES PRIV item prefix+value
- `rtcp-sdes-cname` -- RTCP SDES CNAME custom domain
- `rtcp-sdes-name` -- RTCP SDES NAME field
- `rtp-hdrext-onebyte` -- RTP one-byte header extension RFC 5285
- `rtp-hdrext-twobyte` -- RTP two-byte header extension
- `h323-nonstandard` -- H.323 H-323-UserInformation nonstandard field
- `h248-extension-param` -- H.248/MEGACO extension parameter
- `mgcp-x-header` -- MGCP X-extension header
- `isup-generic-notification` -- ISUP generic notification indicator spare
- `isup-backward-call-ind` -- ISUP optional backward call indicator spare
- `isup-user-to-user-info` -- ISUP User-to-User Information IE
- `ss7-map-extension` -- SS7 MAP extension container OID
- `diameter-avp-vendor` -- Diameter vendor-specific AVP data
- `diameter-oc-olr-avp` -- Diameter OC-OLR vendor-specific extension
- `radius-vsa-subtype` -- RADIUS VSA sub-type data
- `m3ua-routing-context` -- M3UA routing context padding
- `sctp-chunk-padding` -- SCTP user data chunk padding
- `webrtc-datachannel-label` -- WebRTC data channel label
- `webrtc-datachannel-proto` -- WebRTC data channel subprotocol
- `webrtc-turn-username` -- WebRTC TURN username field
- `stun-username-attr` -- STUN USERNAME attribute value
- `stun-unknown-attr` -- STUN unknown-attribute TLV data
- `ice-ufrag` -- ICE ufrag field encoding
- `ice-pwd` -- ICE password field encoding

---

## Category 8: Financial and Trading Protocol Fields (~150 adapters)

- `fix-tag58-text` -- FIX tag 58 Text field
- `fix-tag354-encodedtext` -- FIX tag 354 EncodedText field
- `fix-tag58-execrpt` -- FIX tag 58 on ExecutionReport
- `fix-tag207-securityexchange` -- FIX SecurityExchange field padding
- `fix-tag58-ordercancelreject` -- FIX tag 58 on OrderCancelReject
- `fix-tag58-businessmessreject` -- FIX tag 58 on BusinessMessageReject
- `swift-mt72` -- SWIFT MT 72 Sender to Receiver Information
- `swift-mt79` -- SWIFT MT 79 Narrative for Amendments
- `swift-mt70-remittance` -- SWIFT MT 70 Remittance Information
- `swift-mt140-comment` -- SWIFT MT 140 sending bank comment
- `iso20022-ustrd` -- ISO 20022 Ustrd unstructured remittance info
- `iso20022-addtlinf` -- ISO 20022 AddtlInf additional information
- `sepa-endtoendid` -- SEPA payment EndToEndId encoding
- `sepa-remittance` -- SEPA unstructured remittance information
- `iso20022-purpose-addtl` -- ISO 20022 purpose code additional info
- `xbrl-footnotelink-label` -- XBRL footnoteLink label arc
- `xbrl-entity-identifier` -- XBRL entity identifier scheme field
- `fpml-trade-remark` -- FpML trade remark element
- `itch50-stock-locate` -- Nasdaq ITCH 5.0 stock locate field (2 bytes)
- `ouch-order-token` -- OUCH 4.x order token field (14 bytes)
- `glimpse-event-timestamp` -- GLIMPSE system event timestamp encoding
- `cme-mdp3-security-desc` -- CME MDP3 SecurityDesc field
- `ice-mdf-note` -- ICE Market Data Feed note field
- `cqg-api-comment` -- CQG API comment field
- `bloomberg-override-comment` -- Bloomberg BLPAPI override type 2 comment
- `openfigi-name` -- OpenFIGI name field
- `lei-registration-data` -- GLEIF LEI registration additional data
- `dtcc-trade-id` -- DTCC trade ID encoding
- `cpls-clearance-comment` -- CPLS instruction comment
- `swift-gpi-end-to-end` -- SWIFT gpi end-to-end tracking reference

---

## Category 9: Government and Legal Data Formats (~100 adapters)

- `edgar-sgml-name` -- EDGAR SGML CONFORMED-NAME header
- `edgar-json-description` -- EDGAR full-submission JSON description
- `sec-xbrl-context-label` -- SEC XBRL context label field
- `sec-xbrl-unit-measure` -- SEC XBRL unit measure URI encoding
- `uspto-patent-claim-comment` -- USPTO patent claim XML comment
- `epo-family-desc` -- EPO OPS family description
- `akoma-ntoso-notes` -- Akoma Ntoso FRBRnotes annotation
- `ecf-filing-note` -- ECF court filing metadata note
- `pacer-docket-text` -- PACER docket entry text
- `oscal-remark` -- OSCAL system-security-plan remark
- `openreferral-service-desc` -- OpenReferral service description
- `niem-annotation` -- NIEM extension schema annotation
- `ubl-invoice-note` -- UBL invoice note element
- `en16931-payment-info` -- CEN EN 16931 payment means information
- `peppol-bis-note` -- PEPPOL BIS note element
- `gs1-trade-item-desc` -- GS1 trade item description
- `gpc-attribute-value` -- GPC brick attribute value description
- `uncefact-trade-desc` -- UN/CEFACT trade description
- `openlegaldata-note` -- OpenLegalData annotation note
- `eurlex-comment` -- EUR-Lex document note
- `lexml-comment` -- LexML Brazil annotation
- `lii-annotation` -- LII Cornell annotation text
- `canlii-note` -- CanLII Canadian legal note
- `courtlistener-note` -- CourtListener annotation
- `recap-docket-note` -- RECAP Archive docket entry note
- `regulations-gov-comment` -- Regulations.gov public comment
- `federalregister-note` -- Federal Register rule comment

---

## Category 10: Miscellaneous Novel Substrates (~150 adapters)

### Amateur radio / RF protocols
- `nmea-proprietary` -- NMEA proprietary sentence field (PGRMZ, PGRME, PTNL etc.)
- `ais-type14` -- AIS NMEA type 14 safety broadcast text
- `ais-type6` -- AIS type 6 addressed binary message
- `ais-type12` -- AIS type 12 addressed safety message
- `aprs-comment` -- APRS packet comment field
- `aprs-status` -- APRS status text message
- `aprs-message` -- APRS message text (67 chars)
- `wspr-message` -- WSPR callsign+grid+power encoding (50 bits)
- `ft8-freetext` -- FT8 free-text message (13 chars)
- `js8call-message` -- JS8Call message field
- `sstv-header` -- SSTV image header comment (mode-dependent)
- `psk31-text` -- PSK31 text payload
- `dmr-data-call` -- DMR talkgroup data call payload
- `dstar-dprs` -- D-STAR DPRS comment field
- `pocsag-message` -- POCSAG numeric/alphanumeric message
- `flex-pager` -- FLEX pager message content
- `acars-text` -- ACARS message text field
- `vdl-m2-remark` -- VDL mode 2 CM-15 remark field
- `ads-b-squawk` -- ADS-B squawk (Mode C) encoding
- `asterix-cat48-spf` -- ASTERIX category 48 special purpose field

### Space / satellite
- `ccsds-comment` -- CCSDS packet secondary header comment octets
- `tm-frame-vc-counter` -- CCSDS TM frame virtual channel counter encoding
- `tc-segment-header` -- CCSDS TC segment header spare bits
- `space-packet-apid` -- CCSDS space packet APID spare bits
- `sle-service-comment` -- SLE service management comment field
- `tle-name-line` -- Two-Line Element set name line (24 chars)

### Transportation / mobility
- `nmea-gga-comment` -- NMEA GGA antenna height field encoding
- `can-bus-comment` -- CAN bus extended frame ID spare bits
- `obd2-pid-custom` -- OBD-II custom PID data (mode 22 / mode 2F)
- `j1708-component-id` -- SAE J1708 component ID parameter encoding
- `lin-bus-frame-id` -- LIN bus frame ID spare bits
- `flexray-static-slot` -- FlexRay static slot payload encoding
- `most-control-msg` -- MOST150 control message user data
- `ethernet-fcs-padding` -- Ethernet minimum frame padding bytes
- `macsec-sci-port` -- MACsec SCI port identifier encoding

### Biological / physical
- `pcr-primer-name` -- PCR primer name comment encoding
- `sequencing-run-comment` -- NGS FASTQ run comment field
- `lab-notebook-hash` -- ELN (electronic lab notebook) hash annotation
- `physical-qr-payload` -- QR code structured append message
- `pdf417-macro-file-id` -- PDF417 macro file ID field
- `datamatrix-struct` -- Data Matrix structured append segment
- `aztec-struct` -- Aztec Code structured append mode
- `gs1-digital-link-ext` -- GS1 Digital Link custom attribute extension

### Temporal / esoteric
- `leap-second-announcement` -- NTP leap second announcement encoding
- `ptp-ieee1588-tlv` -- PTP IEEE 1588 TLV extension data
- `irig-b-control` -- IRIG-B timecode control function bits
- `dcf77-bit-encoding` -- DCF77 radio time signal bit stuffing
- `wwvb-phase-mod` -- WWVB phase modulation encoding
- `gps-subframe-reserved` -- GPS L1 C/A subframe reserved bits

---

## Implementation Conventions

All new adapters follow the same ABC established in waves 1-4:

```python
_ADAPTER_NAME = "protocol-name"

# Platform guard (Linux-only adapters only):
if sys.platform != "linux":
    raise ImportError("requires Linux")

class ProtocolNameAdapter(BaseAdapter):
    def write_chunk(self, data: str) -> StoredChunkRef: ...
    def read_chunk(self, ref: StoredChunkRef) -> str: ...
    def delete_chunk(self, ref: StoredChunkRef) -> None: ...
    def list_chunks(self, manifest_id: str) -> list[StoredChunkRef]: ...
    def health_check(self) -> bool: ...
    def close(self) -> None: ...
    def profile(self) -> AdapterProfile: ...
```

- CLI adapters: `asyncio.create_subprocess_exec`
- ctypes adapters: `ctypes.CDLL("libc.so.6")` / `ctypes.CDLL("librt.so.1")`
- `StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps(...))`
- Credential-gated tests: `@pytest.mark.skipif(not os.getenv("..."), reason="...")`
- Root-required adapters: `health_check()` returns `False` when not privileged
- All dev on `neitzert/picard-dev`; never push to `neitzert/picard` without joint review

---

## Count Projection

| After wave | Adapters |
|------------|---------|
| Current (wave 4) | 1,112 |
| After wave 5 | ~1,700 |
| After wave 6 | ~2,300 |
| After wave 7 | ~2,800 |
| After wave 8 | ~3,300 |
| After wave 9 | ~4,000 |
| After wave 10 | ~5,000 |

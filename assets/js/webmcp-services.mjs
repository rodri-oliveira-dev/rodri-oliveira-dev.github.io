/**
 * Browser-independent handlers for the versioned services and contact draft contracts.
 * Keep the definitions in sync with docs/contracts/ and the CI parity checks.
 */
import {
  SERVICES_CONTRACT_VERSION, SERVICES_SUPPORTED_LANGUAGES, SERVICES_PAGE_URLS,
  SERVICES_SERVICE_IDS, SERVICES_CONTACT_EMAIL, SERVICES_LINKEDIN_URL,
  SERVICES_CATALOG,
} from "./webmcp-services-data.mjs";

const ERROR_MESSAGES = Object.freeze({
  "pt-BR": {
    "INVALID_INPUT": "Parâmetros inválidos para",
    "UNSUPPORTED_LANGUAGE": "Idioma não suportado. Use pt-BR, en ou es-419.",
    "SERVICE_NOT_FOUND": "Serviço não encontrado."
  },
  "en": {
    "INVALID_INPUT": "Invalid arguments for",
    "UNSUPPORTED_LANGUAGE": "Unsupported language. Use pt-BR, en or es-419.",
    "SERVICE_NOT_FOUND": "Service not found."
  },
  "es-419": {
    "INVALID_INPUT": "Parámetros no válidos para",
    "UNSUPPORTED_LANGUAGE": "Idioma no admitido. Usa pt-BR, en o es-419.",
    "SERVICE_NOT_FOUND": "Servicio no encontrado."
  }
});
const SERVICE_TOOL_DEFINITIONS = Object.freeze({
  "getServices": {
    "title": {
      "pt-BR": "Consultar serviços",
      "en": "Get services",
      "es-419": "Consultar servicios"
    },
    "description": {
      "pt-BR": "Lista as quatro frentes públicas de serviços profissionais.",
      "en": "List the four public professional service areas.",
      "es-419": "Enumera las cuatro áreas públicas de servicios profesionales."
    },
    "annotations": {
      "readOnlyHint": true,
      "idempotentHint": true,
      "openWorldHint": false,
      "consequentialHint": false
    },
    "inputSchema": {
      "type": "object",
      "properties": {
        "language": {
          "type": "string",
          "enum": [
            "pt-BR",
            "en",
            "es-419"
          ]
        }
      },
      "required": [],
      "additionalProperties": false
    },
    "outputSchema": {
      "oneOf": [
        {
          "type": "object",
          "properties": {
            "contractVersion": {
              "type": "string",
              "const": "1.0.0"
            },
            "language": {
              "type": "string",
              "enum": [
                "pt-BR",
                "en",
                "es-419"
              ]
            },
            "sourceUrl": {
              "type": "string",
              "format": "uri"
            },
            "services": {
              "type": "array",
              "items": {
                "type": "object",
                "properties": {
                  "id": {
                    "type": "string",
                    "enum": [
                      "architecture-review",
                      "dotnet-modernization",
                      "apis-distributed-systems",
                      "technical-decision-support"
                    ]
                  },
                  "title": {
                    "type": "string",
                    "minLength": 1
                  },
                  "description": {
                    "type": "string",
                    "minLength": 1
                  }
                },
                "required": [
                  "id",
                  "title",
                  "description"
                ],
                "additionalProperties": false
              },
              "minItems": 4,
              "maxItems": 4
            },
            "engagementNote": {
              "type": "string",
              "minLength": 1
            }
          },
          "required": [
            "contractVersion",
            "language",
            "sourceUrl",
            "services",
            "engagementNote"
          ],
          "additionalProperties": false
        },
        {
          "type": "object",
          "properties": {
            "contractVersion": {
              "type": "string",
              "const": "1.0.0"
            },
            "language": {
              "type": "string",
              "enum": [
                "pt-BR",
                "en",
                "es-419"
              ]
            },
            "error": {
              "type": "object",
              "properties": {
                "code": {
                  "type": "string",
                  "enum": [
                    "INVALID_INPUT",
                    "UNSUPPORTED_LANGUAGE"
                  ]
                },
                "message": {
                  "type": "string",
                  "minLength": 1
                }
              },
              "required": [
                "code",
                "message"
              ],
              "additionalProperties": false
            },
            "availableIds": {
              "type": "array",
              "items": {
                "type": "string",
                "enum": [
                  "architecture-review",
                  "dotnet-modernization",
                  "apis-distributed-systems",
                  "technical-decision-support"
                ]
              },
              "minItems": 4,
              "maxItems": 4
            }
          },
          "required": [
            "contractVersion",
            "language",
            "error"
          ],
          "additionalProperties": false
        }
      ]
    }
  },
  "getServiceDetails": {
    "title": {
      "pt-BR": "Detalhes do serviço",
      "en": "Get service details",
      "es-419": "Consultar detalles del servicio"
    },
    "description": {
      "pt-BR": "Consulta a descrição de um serviço e possíveis resultados condicionados ao escopo acordado.",
      "en": "Retrieve a service description and possible outcomes subject to the agreed scope.",
      "es-419": "Consulta la descripción de un servicio y sus posibles resultados sujetos al alcance acordado."
    },
    "annotations": {
      "readOnlyHint": true,
      "idempotentHint": true,
      "openWorldHint": false,
      "consequentialHint": false
    },
    "inputSchema": {
      "type": "object",
      "properties": {
        "language": {
          "type": "string",
          "enum": [
            "pt-BR",
            "en",
            "es-419"
          ]
        },
        "serviceId": {
          "type": "string",
          "minLength": 1,
          "maxLength": 80,
          "pattern": "^[a-z][a-z0-9-]*$"
        }
      },
      "required": [
        "serviceId"
      ],
      "additionalProperties": false
    },
    "outputSchema": {
      "oneOf": [
        {
          "type": "object",
          "properties": {
            "contractVersion": {
              "type": "string",
              "const": "1.0.0"
            },
            "language": {
              "type": "string",
              "enum": [
                "pt-BR",
                "en",
                "es-419"
              ]
            },
            "sourceUrl": {
              "type": "string",
              "format": "uri"
            },
            "service": {
              "type": "object",
              "properties": {
                "id": {
                  "type": "string",
                  "enum": [
                    "architecture-review",
                    "dotnet-modernization",
                    "apis-distributed-systems",
                    "technical-decision-support"
                  ]
                },
                "title": {
                  "type": "string",
                  "minLength": 1
                },
                "description": {
                  "type": "string",
                  "minLength": 1
                },
                "potentialOutputs": {
                  "type": "array",
                  "items": {
                    "type": "string",
                    "minLength": 1
                  },
                  "maxItems": 2
                },
                "scopeNote": {
                  "type": "string",
                  "minLength": 1
                }
              },
              "required": [
                "id",
                "title",
                "description",
                "potentialOutputs",
                "scopeNote"
              ],
              "additionalProperties": false
            }
          },
          "required": [
            "contractVersion",
            "language",
            "sourceUrl",
            "service"
          ],
          "additionalProperties": false
        },
        {
          "type": "object",
          "properties": {
            "contractVersion": {
              "type": "string",
              "const": "1.0.0"
            },
            "language": {
              "type": "string",
              "enum": [
                "pt-BR",
                "en",
                "es-419"
              ]
            },
            "error": {
              "type": "object",
              "properties": {
                "code": {
                  "type": "string",
                  "enum": [
                    "INVALID_INPUT",
                    "UNSUPPORTED_LANGUAGE",
                    "SERVICE_NOT_FOUND"
                  ]
                },
                "message": {
                  "type": "string",
                  "minLength": 1
                }
              },
              "required": [
                "code",
                "message"
              ],
              "additionalProperties": false
            },
            "availableIds": {
              "type": "array",
              "items": {
                "type": "string",
                "enum": [
                  "architecture-review",
                  "dotnet-modernization",
                  "apis-distributed-systems",
                  "technical-decision-support"
                ]
              },
              "minItems": 4,
              "maxItems": 4
            }
          },
          "required": [
            "contractVersion",
            "language",
            "error"
          ],
          "additionalProperties": false
        }
      ]
    }
  },
  "getEngagementProcess": {
    "title": {
      "pt-BR": "Abordagem de trabalho",
      "en": "Get engagement process",
      "es-419": "Consultar el proceso de colaboración"
    },
    "description": {
      "pt-BR": "Explica as três etapas da abordagem profissional apresentadas no site.",
      "en": "Explain the three professional engagement steps described on the site.",
      "es-419": "Explica las tres etapas del enfoque profesional descritas en el sitio."
    },
    "annotations": {
      "readOnlyHint": true,
      "idempotentHint": true,
      "openWorldHint": false,
      "consequentialHint": false
    },
    "inputSchema": {
      "type": "object",
      "properties": {
        "language": {
          "type": "string",
          "enum": [
            "pt-BR",
            "en",
            "es-419"
          ]
        }
      },
      "required": [],
      "additionalProperties": false
    },
    "outputSchema": {
      "oneOf": [
        {
          "type": "object",
          "properties": {
            "contractVersion": {
              "type": "string",
              "const": "1.0.0"
            },
            "language": {
              "type": "string",
              "enum": [
                "pt-BR",
                "en",
                "es-419"
              ]
            },
            "sourceUrl": {
              "type": "string",
              "format": "uri"
            },
            "introduction": {
              "type": "string",
              "minLength": 1
            },
            "steps": {
              "type": "array",
              "items": {
                "type": "object",
                "properties": {
                  "id": {
                    "type": "string",
                    "enum": [
                      "context",
                      "alternatives",
                      "next-steps"
                    ]
                  },
                  "title": {
                    "type": "string",
                    "minLength": 1
                  },
                  "description": {
                    "type": "string",
                    "minLength": 1
                  }
                },
                "required": [
                  "id",
                  "title",
                  "description"
                ],
                "additionalProperties": false
              },
              "minItems": 3,
              "maxItems": 3
            }
          },
          "required": [
            "contractVersion",
            "language",
            "sourceUrl",
            "introduction",
            "steps"
          ],
          "additionalProperties": false
        },
        {
          "type": "object",
          "properties": {
            "contractVersion": {
              "type": "string",
              "const": "1.0.0"
            },
            "language": {
              "type": "string",
              "enum": [
                "pt-BR",
                "en",
                "es-419"
              ]
            },
            "error": {
              "type": "object",
              "properties": {
                "code": {
                  "type": "string",
                  "enum": [
                    "INVALID_INPUT",
                    "UNSUPPORTED_LANGUAGE"
                  ]
                },
                "message": {
                  "type": "string",
                  "minLength": 1
                }
              },
              "required": [
                "code",
                "message"
              ],
              "additionalProperties": false
            },
            "availableIds": {
              "type": "array",
              "items": {
                "type": "string",
                "enum": [
                  "architecture-review",
                  "dotnet-modernization",
                  "apis-distributed-systems",
                  "technical-decision-support"
                ]
              },
              "minItems": 4,
              "maxItems": 4
            }
          },
          "required": [
            "contractVersion",
            "language",
            "error"
          ],
          "additionalProperties": false
        }
      ]
    }
  },
  "getConsultingContact": {
    "title": {
      "pt-BR": "Contato para consultoria",
      "en": "Get consulting contact",
      "es-419": "Obtener contacto de consultoría"
    },
    "description": {
      "pt-BR": "Consulta canais de contato públicos e orientações para uma conversa inicial; não envia mensagens.",
      "en": "Get public contact channels and initial outreach guidance; does not send messages.",
      "es-419": "Consulta los canales públicos de contacto y las indicaciones iniciales; no envía mensajes."
    },
    "annotations": {
      "readOnlyHint": true,
      "idempotentHint": true,
      "openWorldHint": false,
      "consequentialHint": false
    },
    "inputSchema": {
      "type": "object",
      "properties": {
        "language": {
          "type": "string",
          "enum": [
            "pt-BR",
            "en",
            "es-419"
          ]
        }
      },
      "required": [],
      "additionalProperties": false
    },
    "outputSchema": {
      "oneOf": [
        {
          "type": "object",
          "properties": {
            "contractVersion": {
              "type": "string",
              "const": "1.0.0"
            },
            "language": {
              "type": "string",
              "enum": [
                "pt-BR",
                "en",
                "es-419"
              ]
            },
            "sourceUrl": {
              "type": "string",
              "format": "uri"
            },
            "email": {
              "type": "string",
              "format": "email"
            },
            "emailUrl": {
              "type": "string",
              "minLength": 1
            },
            "linkedInUrl": {
              "type": "string",
              "format": "uri"
            },
            "guidance": {
              "type": "string",
              "minLength": 1
            }
          },
          "required": [
            "contractVersion",
            "language",
            "sourceUrl",
            "email",
            "emailUrl",
            "linkedInUrl",
            "guidance"
          ],
          "additionalProperties": false
        },
        {
          "type": "object",
          "properties": {
            "contractVersion": {
              "type": "string",
              "const": "1.0.0"
            },
            "language": {
              "type": "string",
              "enum": [
                "pt-BR",
                "en",
                "es-419"
              ]
            },
            "error": {
              "type": "object",
              "properties": {
                "code": {
                  "type": "string",
                  "enum": [
                    "INVALID_INPUT",
                    "UNSUPPORTED_LANGUAGE"
                  ]
                },
                "message": {
                  "type": "string",
                  "minLength": 1
                }
              },
              "required": [
                "code",
                "message"
              ],
              "additionalProperties": false
            },
            "availableIds": {
              "type": "array",
              "items": {
                "type": "string",
                "enum": [
                  "architecture-review",
                  "dotnet-modernization",
                  "apis-distributed-systems",
                  "technical-decision-support"
                ]
              },
              "minItems": 4,
              "maxItems": 4
            }
          },
          "required": [
            "contractVersion",
            "language",
            "error"
          ],
          "additionalProperties": false
        }
      ]
    }
  }
});

function failure(language,code,toolName){
 const message=ERROR_MESSAGES[language][code];
 return {contractVersion:SERVICES_CONTRACT_VERSION,language,error:{code,message:code==="INVALID_INPUT"?`${message} ${toolName}.`:message}};
}

function resolveCall(input,page,toolName) {
 if(input===null||typeof input!=="object"||Array.isArray(input)||
   ![Object.prototype,null].includes(Object.getPrototypeOf(input))) {
   return {error:failure(page,"INVALID_INPUT",toolName)};
 }
 const explicit=Object.prototype.hasOwnProperty.call(input,"language");
 const language=explicit? (SERVICES_SUPPORTED_LANGUAGES.includes(input.language)?input.language:null):page;
 if(language===null)return {error:failure(page,"UNSUPPORTED_LANGUAGE",toolName)};
 const expected=toolName==="getServiceDetails"?["language","serviceId"]:["language"];
 if(Reflect.ownKeys(input).some(key=>typeof key!=="string"||!expected.includes(key))) {
   return {error:failure(language,"INVALID_INPUT",toolName)};
 }
 if(toolName==="getServiceDetails"&&(
   typeof input.serviceId!=="string"||
   input.serviceId.length===0||
   input.serviceId.length>80||
   !/^[a-z][a-z0-9-]*$/.test(input.serviceId)
 ))return {error:failure(language,"INVALID_INPUT",toolName)};
 return {language};
}

export function createServiceTools(pageLocale="pt-BR"){
 const page=SERVICES_SUPPORTED_LANGUAGES.includes(pageLocale)?pageLocale:"pt-BR";
 return ["getServices","getServiceDetails","getEngagementProcess","getConsultingContact"].map((name)=>{
   const metadata=SERVICE_TOOL_DEFINITIONS[name];
   return {
     name,
     title:metadata.title[page],
     description:metadata.description[page],
     inputSchema:metadata.inputSchema,
     outputSchema:metadata.outputSchema,
     annotations:metadata.annotations,
     execute(input={}){
       const resolved=resolveCall(input,page,name);
       if(resolved.error)return resolved.error;
       const language=resolved.language;
       const data=SERVICES_CATALOG[language];
       const base={contractVersion:SERVICES_CONTRACT_VERSION,language,sourceUrl:SERVICES_PAGE_URLS[language]};
       switch(name){
         case "getServices":
           return {...base,services:data.services.map(({id,title,description})=>({id,title,description})),engagementNote:data.engagementNote};
         case "getServiceDetails": {
           const service=data.services.find(item=>item.id===input.serviceId);
           if(!service)return {...failure(language,"SERVICE_NOT_FOUND",name),availableIds:[...SERVICES_SERVICE_IDS]};
           return {...base,service:{id:service.id,title:service.title,description:service.description,potentialOutputs:[...data.potentialOutputs],scopeNote:data.scopeNote}};
         }
         case "getEngagementProcess":
           return {...base,introduction:data.process.introduction,steps:data.process.steps.map(({id,title,description})=>({id,title,description}))};
         case "getConsultingContact":
           return {...base,email:SERVICES_CONTACT_EMAIL,emailUrl:data.contact.emailUrl,linkedInUrl:SERVICES_LINKEDIN_URL,guidance:data.contact.guidance};
         default:
           // Unreachable for the four names in this contract.
           return failure(language,"INVALID_INPUT",name);
       }
     }
   };
 });
}

const CONTACT_DRAFT_NAME = "generateContactDraft";
const CONTACT_DRAFT_COPY = {
  "pt-BR": {
    title: "Preparar rascunho de contato",
    description: "Prepara um rascunho de e-mail para conversar sobre um serviço, usando apenas informações que a pessoa escolheu compartilhar.",
    subject: (service) => `Contato profissional — ${service}`,
    opening: (service) => `Olá, Rodrigo! Gostaria de conversar sobre o serviço “${service}”.`,
    email: (address) => `Para responder, você pode usar ${address}.`,
    closing: "Agradeço pela atenção.",
    notice: "Nenhuma mensagem foi enviada. Revise o rascunho e envie o e-mail manualmente.",
  },
  en: {
    title: "Draft a professional inquiry",
    description: "Drafts an email about a service using only the details the visitor chooses to share.",
    subject: (service) => `Service inquiry — ${service}`,
    opening: (service) => `Hi Rodrigo, I'd like to discuss your “${service}” service.`,
    email: (address) => `You can reply to me at ${address}.`,
    closing: "Thank you for your time.",
    notice: "Nothing was sent. Review the draft and send the email manually.",
  },
  "es-419": {
    title: "Preparar un borrador de contacto",
    description: "Prepara un borrador de correo para conversar sobre un servicio con los datos que la persona decida compartir.",
    subject: (service) => `Consulta profesional — ${service}`,
    opening: (service) => `Hola, Rodrigo. Me gustaría conversar sobre el servicio «${service}».`,
    email: (address) => `Puedes responderme a ${address}.`,
    closing: "Gracias por tu tiempo.",
    notice: "No se envió ningún mensaje. Revisa el borrador y envía el correo manualmente.",
  },
};

// Reject markup delimiters, control characters and characters that can change
// text direction or introduce invisible line breaks. Draft fields are plain text.
const DRAFT_TEXT = String.raw`^(?!\s*$)[^<>\u0000-\u001f\u007f-\u009f\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069]+(?![\s\S])`;
const EMAIL_ATOM = "[A-Za-z0-9_+%'-]+";
const EMAIL_LABEL = "[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?";
const DRAFT_EMAIL = String.raw`^(?=.{1,64}@)${EMAIL_ATOM}(?:\.${EMAIL_ATOM})*@${EMAIL_LABEL}(?:\.${EMAIL_LABEL})+(?![\s\S])`;
const draftFields = {
  language: { type: "string", enum: SERVICES_SUPPORTED_LANGUAGES },
  serviceId: { type: "string", enum: SERVICES_SERVICE_IDS },
  summary: { type: "string", minLength: 1, maxLength: 600, pattern: DRAFT_TEXT },
  name: { type: "string", minLength: 1, maxLength: 100, pattern: DRAFT_TEXT },
  email: { type: "string", format: "email", maxLength: 254, pattern: DRAFT_EMAIL },
};
const draftInputSchema = {
  type: "object", properties: draftFields, required: ["serviceId", "summary"], additionalProperties: false,
};
const draftOutputFields = {
  contractVersion: { type: "string", const: SERVICES_CONTRACT_VERSION },
  language: draftFields.language,
  sourceUrl: { type: "string", format: "uri" },
  to: { type: "string", format: "email", const: SERVICES_CONTACT_EMAIL },
  subject: { type: "string", minLength: 1 },
  body: { type: "string", minLength: 1 },
  notice: { type: "string", minLength: 1 },
};
const draftOutputSchema = {
  oneOf: [
    { type: "object", properties: draftOutputFields, required: Object.keys(draftOutputFields), additionalProperties: false },
    SERVICE_TOOL_DEFINITIONS.getServiceDetails.outputSchema.oneOf[1],
  ],
};

function validDraftText(value, schema) {
  return typeof value === "string" && value.length <= schema.maxLength * 2 &&
    [...value].length <= schema.maxLength && new RegExp(schema.pattern, "u").test(value) &&
    !/\p{Cs}/u.test(value);
}

export function createContactDraftTool(pageLocale = "pt-BR") {
  const page = SERVICES_SUPPORTED_LANGUAGES.includes(pageLocale) ? pageLocale : "pt-BR";
  return {
    name: CONTACT_DRAFT_NAME,
    title: CONTACT_DRAFT_COPY[page].title,
    description: CONTACT_DRAFT_COPY[page].description,
    inputSchema: draftInputSchema,
    outputSchema: draftOutputSchema,
    annotations: { readOnlyHint: true, consequentialHint: false, untrustedContentHint: true },
    execute(input) {
      if (input === null || typeof input !== "object" ||
          ![Object.prototype, null].includes(Object.getPrototypeOf(input))) {
        return failure(page, "INVALID_INPUT", CONTACT_DRAFT_NAME);
      }
      const fields = Object.getOwnPropertyDescriptors(input);
      if (Reflect.ownKeys(fields).some((key) => !Object.hasOwn(draftFields, key) || !Object.hasOwn(fields[key], "value"))) {
        return failure(page, "INVALID_INPUT", CONTACT_DRAFT_NAME);
      }
      const language = fields.language ? fields.language.value : page;
      if (!SERVICES_SUPPORTED_LANGUAGES.includes(language)) {
        return failure(page, "UNSUPPORTED_LANGUAGE", CONTACT_DRAFT_NAME);
      }
      const serviceId = fields.serviceId?.value;
      const summary = fields.summary?.value;
      const name = fields.name?.value;
      const email = fields.email?.value;
      if (typeof serviceId !== "string" || serviceId.length > 80 || !/^[a-z][a-z0-9-]*$/.test(serviceId) ||
          !validDraftText(summary, draftFields.summary) ||
          (fields.name && !validDraftText(name, draftFields.name)) ||
          (fields.email && !validDraftText(email, draftFields.email))) {
        return failure(language, "INVALID_INPUT", CONTACT_DRAFT_NAME);
      }
      const service = SERVICES_CATALOG[language].services.find(({ id }) => id === serviceId);
      if (!service) {
        return { ...failure(language, "SERVICE_NOT_FOUND", CONTACT_DRAFT_NAME), availableIds: [...SERVICES_SERVICE_IDS] };
      }
      const copy = CONTACT_DRAFT_COPY[language];
      const body = [copy.opening(service.title), summary.trim()];
      if (email) body.push(copy.email(email));
      body.push(name ? `${copy.closing}\n${name.trim()}` : copy.closing);
      return {
        contractVersion: SERVICES_CONTRACT_VERSION, language, sourceUrl: SERVICES_PAGE_URLS[language],
        to: SERVICES_CONTACT_EMAIL, subject: copy.subject(service.title), body: body.join("\n\n"), notice: copy.notice,
      };
    },
  };
}

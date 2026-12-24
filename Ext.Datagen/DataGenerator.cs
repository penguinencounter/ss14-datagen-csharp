using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.IO;
using System.Threading.Tasks;
using Ext.Datagen.Vendor.GameTest;
using NetSerializer;
using Robust.Shared.GameObjects;
using Robust.Shared.IoC;
using Robust.Shared.Prototypes;
using Robust.Shared.Serialization;
using Robust.Shared.Serialization.Manager;
using Robust.Shared.Serialization.Markdown;
using Robust.Shared.Serialization.Markdown.Validation;
using Robust.Shared.Serialization.Markdown.Value;
using Robust.Shared.Serialization.TypeSerializers.Interfaces;
using Robust.UnitTesting;
using YamlDotNet.Core;
using YamlDotNet.RepresentationModel;

namespace Ext.Datagen;

public sealed class DataGenerator : GameTest
{
    // Roslyn is cooked and does not recognize 'Pair' as an instance field for some reason
    [SuppressMessage("Performance", "CA1822:Mark members as static")]
    public async Task RunForServer() => await RunGeneralized(Pair.Server, "server");

    [SuppressMessage("Performance", "CA1822:Mark members as static")]
    public async Task RunForClient() => await RunGeneralized(Pair.Client, "client");

    private static readonly List<string> _interestingIDs = ["JugDexalinPlus", "DexalinPlus"];

    private async Task RunGeneralized(RobustIntegrationTest.IntegrationInstance instance, string context)
    {
        var protoMgr = instance.ResolveDependency<IPrototypeManager>();
        var seriMgr = instance.ResolveDependency<ISerializationManager>();
        var seriCtx = new EntitylessContext(seriMgr);
        foreach (var kindName in protoMgr.GetPrototypeKinds())
        {
            var kind = protoMgr.GetKindType(kindName);
            Console.WriteLine("{0}: {1} ({2})", context, kind, kindName);
            foreach (var proto in protoMgr.EnumeratePrototypes(kind))
            {
                var nodeResult = seriMgr.WriteValue(kind, proto, alwaysWrite: true, context: seriCtx);
                // Attach type information again
                var yaml = nodeResult.ToYamlNode();
                if (yaml is YamlMappingNode mapping)
                    // Put the type at the top of the list of statements so that it looks nice at a glance
                    mapping.Children.Insert(0, "type", kindName);
                else
                    Console.WriteLine(
                        "{0}: \e[91mResult of serializing {1}:{2} is not a mapping\e[0m",
                        context,
                        kindName,
                        proto.ID
                    );

                // from DataNode#Write
                // ReSharper disable once UseAwaitUsing
                using var writer = new StringWriter();
                var stream = new YamlStream {new YamlDocument(yaml)};
                stream.Save(new YamlMappingFix(new Emitter(writer)), false);

                var seriDocument = writer.ToString();
                if (_interestingIDs.Contains(proto.ID))
                    Console.WriteLine("{0}:\n\e[92m{1}\e[0m", context, seriDocument);
            }
        }
    }

    // PrototypeSaveTest.TestEntityUidContext but it doesn't care
    public sealed class EntitylessContext : ISerializationContext, ITypeSerializer<EntityUid, ValueDataNode>
    {
        public SerializationManager.SerializerProvider SerializerProvider { get; }
        public bool WritingReadingPrototypes { get; set; }


        public EntitylessContext(ISerializationManager serMgr)
        {
            SerializerProvider = new SerializationManager.SerializerProvider(serMgr);
            SerializerProvider.RegisterSerializer(this);
        }

        public ValidationNode Validate(ISerializationManager serializationManager, ValueDataNode node,
            IDependencyCollection dependencies, ISerializationContext? context = null) =>
            new ValidatedValueNode(node);

        public EntityUid Read(ISerializationManager serializationManager, ValueDataNode node,
            IDependencyCollection dependencies,
            SerializationHookContext hookCtx, ISerializationContext? context = null,
            ISerializationManager.InstantiationDelegate<EntityUid>? instanceProvider = null) =>
            EntityUid.Parse(node.Value);

        public DataNode Write(ISerializationManager serializationManager, EntityUid value,
            IDependencyCollection dependencies,
            bool alwaysWrite = false, ISerializationContext? context = null)
            => new ValueDataNode(value.ToString());
    }
}

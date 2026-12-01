      private var frontlineLayer:Shape;
      private var frontlineSettings:Sprite;
      private var frontlineDistance:DropdownMenu;
      private var frontlineStyle:DropdownMenu;
      private var frontlineLabel:TextField;
      private var frontlineSegments:Array = [];
      private var frontlineRegions:Array = [];
      private var frontlineSelection:int;
      private var frontlineStyleSelection:int;
      private var frontlineSyncing:Boolean;
      private var frontlineEnabled:Boolean;

      public function as_setFrontlineEnabled(enabled:Boolean):void
      {
         frontlineEnabled = enabled;
         if (enabled && frontlineLayer == null)
         {
            frontlineLayer = new Shape();
            addChildAt(frontlineLayer, getChildIndex(entriesContainer));

            frontlineSettings = new Sprite();
            frontlineLabel = new TextField();
            frontlineLabel.defaultTextFormat = new TextFormat("$FieldFont", 11, 0xE9E2D0);
            frontlineLabel.selectable = false;
            frontlineLabel.mouseEnabled = false;
            frontlineLabel.width = 61;
            frontlineLabel.height = 21;
            frontlineLabel.text = "Frontline";
            frontlineSettings.addChild(frontlineLabel);
            frontlineDistance = createFrontlineDropdown(61, 65, [
               {label:"50 m"}, {label:"100 m"}, {label:"150 m"}]);
            frontlineDistance.addEventListener(ListEvent.INDEX_CHANGE, frontlineDistanceChanged);
            frontlineSettings.addChild(frontlineDistance);
            frontlineStyle = createFrontlineDropdown(129, 83, [
               {label:"Angular"}, {label:"Smooth"}]);
            frontlineStyle.addEventListener(ListEvent.INDEX_CHANGE, frontlineStyleChanged);
            frontlineSettings.addChild(frontlineStyle);
            addChild(frontlineSettings);
         }
         if (frontlineLayer != null)
         {
            frontlineLayer.visible = enabled;
            frontlineSettings.visible = enabled;
            if (!enabled)
            {
               frontlineDistance.close();
               frontlineStyle.close();
               frontlineSegments = [];
               frontlineRegions = [];
            }
         }
         drawFrontline();
      }

      private function createFrontlineDropdown(offset:Number, width:Number, choices:Array):DropdownMenu
      {
         var dropdown:DropdownMenu = App.utils.classFactory.getComponent("DropdownMenuUI", DropdownMenu) as DropdownMenu;
         dropdown.dropdown = "DropdownMenu_ScrollingList";
         dropdown.itemRenderer = "DropDownListItemRendererSound";
         dropdown.width = width;
         dropdown.x = offset;
         dropdown.rowCount = choices.length;
         dropdown.handleScroll = false;
         dropdown.menuDirection = "up";
         dropdown.dataProvider = new DataProvider(choices);
         return dropdown;
      }

      public function as_setFrontlineSettings(distance:int, smooth:Boolean, saveError:Boolean):void
      {
         if (frontlineDistance != null)
         {
            frontlineSyncing = true;
            frontlineDistance.selectedIndex = distance / 50 - 1;
            frontlineStyle.selectedIndex = smooth ? 1 : 0;
            frontlineLabel.text = saveError ? "Save failed" : "Frontline";
            frontlineSyncing = false;
         }
      }

      public function as_takeFrontlineStyle():int
      {
         var selected:int = frontlineStyleSelection;
         frontlineStyleSelection = 0;
         return selected;
      }

      public function as_takeFrontlineDistance():int
      {
         var selected:int = frontlineSelection;
         frontlineSelection = 0;
         return selected;
      }

      private function frontlineStyleChanged(event:ListEvent):void
      {
         if (!frontlineSyncing && event.index >= 0 && event.index <= 1)
         {
            frontlineStyleSelection = event.index + 1;
         }
      }

      private function frontlineDistanceChanged(event:ListEvent):void
      {
         if (!frontlineSyncing && event.index >= 0 && event.index < 3)
         {
            frontlineSelection = (event.index + 1) * 50;
         }
      }

      public function as_drawFrontline(segments:Array, regions:Array):void
      {
         frontlineSegments = segments;
         frontlineRegions = regions;
         drawFrontline();
      }

      override public function setAllowedSizeIndex(index:Number):void
      {
         super.setAllowedSizeIndex(index);
         drawFrontline();
      }

      override protected function onDispose():void
      {
         if (frontlineLayer != null)
         {
            frontlineDistance.removeEventListener(ListEvent.INDEX_CHANGE, frontlineDistanceChanged);
            frontlineDistance.dispose();
            frontlineStyle.removeEventListener(ListEvent.INDEX_CHANGE, frontlineStyleChanged);
            frontlineStyle.dispose();
            removeChild(frontlineSettings);
            removeChild(frontlineLayer);
            frontlineDistance = null;
            frontlineStyle = null;
            frontlineSettings = null;
            frontlineLabel = null;
            frontlineLayer = null;
            frontlineSegments = [];
            frontlineRegions = [];
         }
         super.onDispose();
      }

      private function drawFrontline():void
      {
         if (frontlineLayer == null || background == null)
         {
            return;
         }
         var graphics:Graphics = frontlineLayer.graphics;
         graphics.clear();
         if (!frontlineEnabled || background.width <= 0 || background.height <= 0)
         {
            return;
         }
         frontlineLayer.x = background.x;
         frontlineLayer.y = background.y;
         frontlineSettings.x = background.x + background.width - 212;
         frontlineSettings.y = background.y - 22;
         drawFrontlineRegions(graphics, "ally", 0x9BD386);
         drawFrontlineRegions(graphics, "enemy", 0xF38473);
         drawFrontlineSegments(graphics, 5.5, 0x21251E);
         drawFrontlineSegments(graphics, 2.8, 0xFFEDBC);
      }

      private function drawFrontlineRegions(graphics:Graphics, team:String, color:uint):void
      {
         graphics.lineStyle();
         graphics.beginFill(color, 0.22);
         for each (var region:Array in frontlineRegions)
         {
            if (region[0] != team || region.length < 4)
            {
               continue;
            }
            var first:Array = region[1];
            var firstX:Number = first[0] * background.width;
            var firstY:Number = first[1] * background.height;
            graphics.moveTo(firstX, firstY);
            for (var index:int = 2; index < region.length; ++index)
            {
               var point:Array = region[index];
               graphics.lineTo(point[0] * background.width, point[1] * background.height);
            }
            graphics.lineTo(firstX, firstY);
         }
         graphics.endFill();
      }

      private function drawFrontlineSegments(graphics:Graphics, width:Number, color:uint):void
      {
         for each (var segment:Array in frontlineSegments)
         {
            var style:String = segment[0];
            var faint:Boolean = style == "opening" || style == "outline";
            var alpha:Number = faint ? 0.42 : 0.95;
            var dash:Number = style == "current" ? 0 : (style == "opening" ? 2 : 7);
            graphics.lineStyle(faint ? width * 0.65 : width, color, alpha);
            drawFrontlineStroke(graphics, segment, dash);
         }
      }

      private function drawFrontlineStroke(graphics:Graphics, segment:Array, dash:Number):void
      {
         var x:Number = segment[1][0] * background.width;
         var y:Number = segment[1][1] * background.height;
         var phase:Number = 0;
         var drawing:Boolean = false;
         graphics.moveTo(x, y);
         for (var index:int = 2; index < segment.length; ++index)
         {
            var nextX:Number = segment[index][0] * background.width;
            var nextY:Number = segment[index][1] * background.height;
            if (dash == 0)
            {
               graphics.lineTo(nextX, nextY);
            }
            else
            {
               var dx:Number = nextX - x;
               var dy:Number = nextY - y;
               var length:Number = Math.sqrt(dx * dx + dy * dy);
               var offset:Number = 0;
               var cycle:Number = dash + 5;
               while (offset + 0.00001 < length)
               {
                  var visiblePart:Boolean = phase < dash;
                  var step:Number = Math.min(length - offset, (visiblePart ? dash : cycle) - phase);
                  if (visiblePart)
                  {
                     if (!drawing)
                     {
                        graphics.moveTo(x + dx * offset / length, y + dy * offset / length);
                     }
                     graphics.lineTo(x + dx * (offset + step) / length, y + dy * (offset + step) / length);
                  }
                  drawing = visiblePart;
                  offset += step;
                  phase += step;
                  if (phase + 0.00001 >= cycle)
                  {
                     phase = 0;
                  }
               }
            }
            x = nextX;
            y = nextY;
         }
      }
